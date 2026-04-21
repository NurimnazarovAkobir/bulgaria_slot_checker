"""
🇧🇬 VFS Global — Bulgaria Short Stay / Seasonal Work
Slot Checker Bot (Uzbekistan → Bulgaria)

Xususiyatlari:
- Bir marta login → session saqlaydi
- Har tekshirishda session refresh (hech qachon logout bo'lmaydi)
- CAPTCHA chiqsa → Telegram orqali xabar + manual login talab qiladi
- Slot topilsa → darhol Telegram xabar
- Stealth mode → bot emasdek ko'rinadi
"""

import asyncio
import json
import os
import random
import logging
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from playwright.async_api import async_playwright, TimeoutError as PWTimeout
import telegram

load_dotenv()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  CONFIG — .env dan o'qiladi
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
VFS_EMAIL      = os.getenv("VFS_EMAIL")
VFS_PASSWORD   = os.getenv("VFS_PASSWORD")
TG_TOKEN       = os.getenv("TELEGRAM_TOKEN")
TG_CHAT        = os.getenv("TELEGRAM_CHAT_ID")

# Interval: 15-25 daqiqa orasida random (tabiiy ko'rinish uchun)
MIN_INTERVAL   = int(os.getenv("MIN_INTERVAL", "900"))   # 15 min
MAX_INTERVAL   = int(os.getenv("MAX_INTERVAL", "1500"))  # 25 min

SESSION_FILE   = Path("session.json")
LOG_FILE       = Path("bulgaria_bot.log")

# VFS Uzbekistan → Bulgaria URL
BASE_URL       = "https://visa.vfsglobal.com/uzb/en/bgr"
LOGIN_URL      = f"{BASE_URL}/login"
DASHBOARD_URL  = f"{BASE_URL}/dashboard"
APPT_URL       = f"{BASE_URL}/bgr/appointment"   # bgr = Bulgaria

# Path to Chrome executable and user profile (update as needed)
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"  # Update if different
CHROME_PROFILE = r"C:\Users\HP\AppData\Local\Google\Chrome\User Data\Akobir"  # Update to your profile name

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  LOGGING
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    datefmt="%d.%m %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TELEGRAM
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
async def tg(text: str):
    try:
        bot = telegram.Bot(token=TG_TOKEN)
        await asyncio.wait_for(
            bot.send_message(chat_id=TG_CHAT, text=text, parse_mode="HTML"),
            timeout=10  # 10 seconds timeout
        )
    except asyncio.TimeoutError:
        log.error("Telegram xabari yuborishda timeout")
    except Exception as e:
        log.error(f"Telegram xato: {e}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  SESSION SAQLASH / YUKLASH
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
async def save_session(context):
    state = await context.storage_state()
    SESSION_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    log.info("💾 Session saqlandi")

async def load_session(playwright):
    """Session mavjud bo'lsa yuklab context qaytaradi, yo'q bo'lsa None"""
    if not SESSION_FILE.exists():
        return None
    try:
        browser = await playwright.firefox.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled"]
        )
        context = await browser.new_context(
            storage_state=str(SESSION_FILE),
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0"
            ),
            locale="en-US",
            timezone_id="Asia/Tashkent",
        )
        # Stealth — webdriver belgisini yashirish
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.chrome = { runtime: {} };
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
            Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
        """)
        log.info("✅ Session yuklandi")
        return browser, context
    except Exception as e:
        log.warning(f"Session yuklanmadi: {e}")
        return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  LOGIN (headless=False — siz ko'rasiz va CAPTCHA ni yechasiz)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
async def manual_login(playwright) -> tuple:
    """
    Browser oynasini ochadi — siz login qilasiz (CAPTCHA bo'lsa ham yechasiz).
    Login muvaffaqiyatli bo'lgach session saqlanadi.
    """
    log.info("🔐 Manual login oynasi ochilmoqda...")
    print("\n" + "="*55)
    print("  BRAUZER OYNASI OCHILADI")
    print("  → VFS saytiga login qiling")
    print("  → CAPTCHA bo'lsa — o'zingiz yeching")
    print("  → Login tugmasini bosing")
    print("  → Dashboard ko'ringach bu terminal avtomatik davom etadi")
    print("="*55 + "\n")

    # Use Chrome with persistent context and your real profile
    context = await playwright.chromium.launch_persistent_context(
        user_data_dir=CHROME_PROFILE,
        headless=False,
        executable_path=CHROME_PATH,
        viewport={"width": 1366, "height": 768},
        args=["--no-sandbox", "--disable-blink-features=AutomationControlled"]
    )
    page = await context.new_page()
    await page.goto(LOGIN_URL)
    await page.wait_for_load_state('networkidle')

    # Debug: print all input elements
    inputs = await page.query_selector_all('input')
    log.info(f"Found {len(inputs)} input elements:")
    for i, inp in enumerate(inputs):
        tag = await inp.get_attribute('type')
        name = await inp.get_attribute('name')
        id_attr = await inp.get_attribute('id')
        log.info(f"Input {i}: type={tag}, name={name}, id={id_attr}")

    # Email va parolni avtomatik to'ldirish
    try:
        # Try different selectors for email
        email_selectors = ["input[type='email']", "input[name='email']", "input[id='email']", "input[placeholder*='email']", "input[placeholder*='Email']"]
        email_filled = False
        for sel in email_selectors:
            try:
                await page.wait_for_selector(sel, timeout=2000)
                await slow_type(page, sel, VFS_EMAIL)
                log.info(f"📝 Email kiritildi ({sel})")
                email_filled = True
                break
            except:
                continue
        
        if not email_filled:
            log.warning("Email input topilmadi")
        
        # Try different selectors for password
        password_selectors = ["input[type='password']", "input[name='password']", "input[id='password']", "input[placeholder*='password']", "input[placeholder*='Password']"]
        password_filled = False
        for sel in password_selectors:
            try:
                await page.wait_for_selector(sel, timeout=2000)
                await slow_type(page, sel, VFS_PASSWORD)
                log.info(f"📝 Parol kiritildi ({sel})")
                password_filled = True
                break
            except:
                continue
        
        if not password_filled:
            log.warning("Parol input topilmadi")
        
        if email_filled and password_filled:
            log.info("📝 Email va parol kiritildi. CAPTCHA bo'lsa — o'zingiz yeching...")
        else:
            log.warning("Ba'zi inputlar topilmadi — o'zingiz kiriting")
    except Exception as e:
        log.warning(f"Input to'ldirishda xato: {e} — o'zingiz kiriting")

    # Dashboard ko'ringuncha kutish (max 3 daqiqa)
    log.info("⏳ Login kutilmoqda (max 3 daqiqa)...")
    try:
        await page.wait_for_url("**/dashboard**", timeout=180000)
        log.info("✅ Login muvaffaqiyatli!")
        await save_session(context)
        await tg("✅ <b>VFS Login muvaffaqiyatli!</b>\nBot endi avtomatik ishlaydi 🤖")
    except Exception as e:
        log.error(f"❌ Login xatosi: {e}")
        await tg("❌ Login muvaffaqiyatsiz — brauzer yopildi yoki xato. Botni qayta ishga tushiring")
        # Brauzerni yopish
        await context.close()
        return None, None  # yoki raise

    return context, context


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  SESSION TIRIK EKANLIGINI TEKSHIRISH
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
async def is_session_alive(page) -> bool:
    try:
        await page.goto(DASHBOARD_URL, wait_until="domcontentloaded", timeout=15000)
        await page.wait_for_timeout(1000)
        url = page.url
        if "login" in url.lower() or "sign-in" in url.lower():
            return False
        return True
    except Exception:
        return False


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  ASOSIY SLOT TEKSHIRUVCHI
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
async def check_bulgaria_slot(page) -> dict:
    """
    Bulgaria Short Stay / Seasonal Work slotini tekshiradi.
    Returns: {"found": bool, "details": str}
    """
    try:
        log.info(f"🔍 Bulgaria slot tekshirilmoqda → {APPT_URL}")
        await page.goto(APPT_URL, wait_until="domcontentloaded", timeout=30000)

        # Random insoniy kechikish
        await page.wait_for_timeout(random.randint(1500, 3000))

        # Session muddati tugagan?
        if "login" in page.url.lower():
            return {"found": False, "session_dead": True, "details": "Session tugadi"}

        content = await page.content()
        content_lower = content.lower()

        # ── Slot yo'q iboralari ──────────────────────────────
        no_slot_phrases = [
            "no appointment slots available",
            "no slots available",
            "currently no appointment",
            "appointments are not available",
            "no available appointment",
            "there are no",
        ]
        for phrase in no_slot_phrases:
            if phrase in content_lower:
                return {"found": False, "session_dead": False, "details": f"Slot yo'q ({phrase})"}

        # ── Slot bor iboralari ───────────────────────────────
        slot_phrases = [
            "select appointment date",
            "choose an appointment",
            "available slots",
            "earliest available",
            "select a date",
            "book appointment",
        ]
        for phrase in slot_phrases:
            if phrase in content_lower:
                # Mavjud sanalarni olish
                dates = []
                for selector in [".available-date", "[class*='slot']", "td.available", "button[class*='date']"]:
                    try:
                        els = await page.locator(selector).all_text_contents()
                        dates += [e.strip() for e in els if e.strip() and len(e.strip()) > 2]
                    except Exception:
                        pass

                detail = "Sanalar: " + ", ".join(dates[:5]) if dates else "Sana ma'lumoti topilmadi"
                return {"found": True, "session_dead": False, "details": detail}

        # Aniqlanmadi — sahifa tuzilishi o'zgangan bo'lishi mumkin
        ts = datetime.now().strftime("%H%M%S")
        await page.screenshot(path=f"debug_{ts}.png")
        return {"found": False, "session_dead": False, "details": "Sahifa aniqlanmadi (debug screenshot saqlandi)"}

    except PWTimeout:
        return {"found": False, "session_dead": False, "details": "Timeout xatosi"}
    except Exception as e:
        return {"found": False, "session_dead": False, "details": f"Xato: {e}"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  ASOSIY LOOP
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
async def main():
    log.info("🤖 Bulgaria VFS Bot ishga tushdi")

    async with async_playwright() as pw:

        # ── Session yuklab olishga urinish ─────────────────
        result = await load_session(pw)

        if result is None:
            # Session yo'q — birinchi marta manual login
            log.info("📋 Session topilmadi — manual login kerak")
            browser, context = await manual_login(pw)
            if browser is None:
                log.error("Manual login muvaffaqiyatli emas — dastur to'xtatilmoqda")
                return
        else:
            browser, context = result

        page = await context.new_page()

        await tg(
            "🤖 <b>Bulgaria VFS Bot ishga tushdi!</b>\n\n"
            "🇧🇬 Tekshiriladi: Bulgaria Short Stay / Seasonal Work\n"
            f"⏱ Interval: {MIN_INTERVAL//60}–{MAX_INTERVAL//60} daqiqa (random)\n\n"
            "Slot topilsa darhol xabar beraman! ✅"
        )

        check_count = 0

        while True:
            check_count += 1
            now = datetime.now().strftime("%d.%m.%Y %H:%M")
            log.info(f"\n{'─'*45}")
            log.info(f"#{check_count} Tekshirish — {now}")

            # ── Session tirikligini tekshirish ─────────────
            alive = await is_session_alive(page)

            if not alive:
                log.warning("⚠️ Session tugadi!")
                await tg(
                    "⚠️ <b>VFS Session tugadi!</b>\n\n"
                    "Botni qayta ishga tushiring:\n"
                    "<code>python3 bulgaria_bot.py</code>\n\n"
                    "Brauzer ochiladi → login qiling → bot davom etadi."
                )
                # Qayta login
                await context.close()
                browser, context = await manual_login(pw)
                if browser is None:
                    log.error("Qayta login muvaffaqiyatli emas — dastur to'xtatilmoqda")
                    return
                page = await context.new_page()
                continue

            # ── Slot tekshirish ────────────────────────────
            result = await check_bulgaria_slot(page)

            if result["session_dead"]:
                log.warning("Session o'lik — qayta urinish...")
                alive = await is_session_alive(page)
                if not alive:
                    await context.close()
                    browser, context = await manual_login(pw)
                    if browser is None:
                        log.error("Qayta login muvaffaqiyatli emas — dastur to'xtatilmoqda")
                        return
                    page = await context.new_page()
                continue

            if result["found"]:
                log.info(f"🎉 SLOT TOPILDI! {result['details']}")
                await tg(
                    "🚨 <b>BULGARIA SLOT TOPILDI!</b> 🚨\n\n"
                    "🇧🇬 Short Stay / Seasonal Work\n"
                    f"📅 {result['details']}\n\n"
                    f"🔗 <a href='{APPT_URL}'>Hozir bron qiling!</a>\n\n"
                    f"⏰ {now}"
                )
                # Slot topilganda ham tekshirishni davom ettirish
                log.info("✅ Xabar yuborildi. Tekshirishda davom etilmoqda...")
            else:
                log.info(f"❌ Slot yo'q — {result['details']}")

            # ── Session refresh (har 5 tekshirishda) ───────
            if check_count % 5 == 0:
                log.info("🔄 Session refresh...")
                await page.goto(DASHBOARD_URL, wait_until="domcontentloaded", timeout=15000)
                await save_session(context)

            # ── Keyingi tekshirishgacha random kutish ───────
            wait_sec = random.randint(MIN_INTERVAL, MAX_INTERVAL)
            next_time = datetime.now().strftime("%H:%M")
            log.info(f"💤 {wait_sec // 60} daqiqa kutilmoqda... (keyingi: ~{next_time})")
            await asyncio.sleep(wait_sec)


# Slow, human-like typing for input fields
def slow_type(page, selector, text, min_delay=0.12, max_delay=0.22):
    """Type text into a field one character at a time with random delay (in seconds)."""
    import asyncio
    import random
    async def _type():
        await page.focus(selector)
        await page.fill(selector, "")  # Clear field first
        for char in text:
            await page.type(selector, char)
            await asyncio.sleep(random.uniform(min_delay, max_delay))
    return _type()


if __name__ == "__main__":
    # Config tekshirish
    missing = [v for v, k in [
        (VFS_EMAIL, "VFS_EMAIL"), (VFS_PASSWORD, "VFS_PASSWORD"),
        (TG_TOKEN, "TELEGRAM_TOKEN"), (TG_CHAT, "TELEGRAM_CHAT_ID")
    ] if not v]

    if missing:
        print("❌ .env faylida quyidagilar to'ldirilmagan:")
        for m in missing:
            print(f"   • {m}")
        exit(1)

    asyncio.run(main())
