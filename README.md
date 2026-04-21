# 🇧🇬 Bulgaria VFS Slot Checker Bot
**Uzbekistan → Bulgaria Short Stay / Seasonal Work**

---

## ⚡ Tezkor Ishga Tushirish

### 1-qadam — O'rnatish
```bash
pip install -r requirements.txt
playwright install chromium
playwright install-deps
```

### 2-qadam — `.env` faylini to'ldiring
```
VFS_EMAIL=your@email.com
VFS_PASSWORD=yourpassword
TELEGRAM_TOKEN=BotFather dan olingan token
TELEGRAM_CHAT_ID=@userinfobot dan olingan ID
```

### 3-qadam — Ishga tushiring
```bash
python3 bulgaria_bot.py
```

---

## 🔐 Login Qanday Ishlaydi

```
Birinchi marta:
  → Brauzer oynasi OCHILADI (ko'rinadi)
  → Email/parol avtomatik kiritiladi
  → CAPTCHA bo'lsa — O'ZINGIZ yechasiz
  → Dashboard ko'ringach → session.json saqlandi
  → Brauzer yopiladi, headless rejimga o'tadi

Keyingi marta:
  → session.json dan yuklanadi
  → Login sahifasiga KIRMAYDI
  → To'g'ri tekshirishga o'tadi

Session tugasa:
  → Telegram: "Session tugadi, qayta login kerak"
  → Botni qayta ishga tushirasiz
  → Bir marta CAPTCHA yechasiz
  → Yana haftalab ishlaydi
```

---

## 📱 Telegram Xabarlar

| Holat | Xabar |
|-------|-------|
| Bot start | "Bot ishga tushdi..." |
| Slot yo'q | (xabar yuborilmaydi, faqat log) |
| ✅ Slot topildi | "BULGARIA SLOT TOPILDI! + link" |
| ⚠️ Session tugadi | "Qayta login kerak" |

---

## ⏱ Tekshirish Jadvali

- Har **15-25 daqiqada** (random — tabiiy ko'rinish uchun)
- Har **5 tekshirishda** session refresh qilinadi
- Slot topilsa ham tekshirishda **davom etadi**

---

## 🖥️ Background da Ishlatish

**Linux/Mac:**
```bash
nohup python3 bulgaria_bot.py &
```

**Screen bilan (tavsiya):**
```bash
screen -S bulgaria
python3 bulgaria_bot.py
# Ctrl+A → D (background ga o'tadi)
# Qaytib kirish: screen -r bulgaria
```

---

## 📁 Fayllar

| Fayl | Vazifa |
|------|--------|
| `bulgaria_bot.py` | Asosiy bot |
| `.env` | Login sozlamalari |
| `session.json` | Saqlangan sessiya (avtomatik) |
| `bulgaria_bot.log` | Log fayli |
| `debug_*.png` | Xato paytida screenshot |
