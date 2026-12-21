"""Qoramozor jome masjidi (Bekobod) Telegram kanali uchun avtomatik postlar.

GitHub Actions har 30 daqiqada (soat :07 va :37 da) `python bot.py` ni ishga tushiradi.
Har bir ishga tushish o'z 30 daqiqalik "oynasi"dagi postlarni oladi va aniq vaqtgacha kutib joylaydi.

Qo'lda: python bot.py vaqtlar | python bot.py sinov <nom>
Muhit: BOT_TOKEN, CHANNEL (kanal id), TEST_CHAT (bo'lsa, hamma narsa faqat shu chatga boradi).
"""
import json, os, sys, time, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from adhanpy.PrayerTimes import PrayerTimes
from adhanpy.calculation.CalculationParameters import CalculationParameters
from adhanpy.calculation.Madhab import Madhab

TZ = ZoneInfo("Asia/Tashkent")
BEKOBOD = (40.2208, 69.2697)
HERE = os.path.dirname(os.path.abspath(__file__))
NOMLAR = {"bomdod": "Bomdod", "peshin": "Peshin", "asr": "Asr", "shom": "Shom", "xufton": "Xufton"}
TUZATISH = {}            # masjid taqvimiga moslash, daqiqada: {"peshin": 3}
KUNLIK = {"sunnat": "08:00", "video": "20:00"}   # kunlik postlar vaqti
OYNA_BOSHI, OYNA = 20, 30   # ishga tushgan slotdan 20..50 daqiqa ichidagi postlar


def namoz_vaqtlari(kun):
    p = CalculationParameters(fajr_angle=15, isha_angle=15)
    p.madhab = Madhab.HANAFI
    t = PrayerTimes(BEKOBOD, kun, calculation_parameters=p, time_zone=TZ)
    v = {"bomdod": t.fajr, "peshin": t.dhuhr, "asr": t.asr, "shom": t.maghrib, "xufton": t.isha}
    return {k: x.replace(second=0, microsecond=0) + timedelta(minutes=TUZATISH.get(k, 0)) for k, x in v.items()}


def kun_postlari(kun):
    postlar = dict(namoz_vaqtlari(kun))
    for nom, hm in KUNLIK.items():
        h, m = map(int, hm.split(":"))
        postlar[nom] = datetime(kun.year, kun.month, kun.day, h, m, tzinfo=TZ)
    return postlar


def tg(method, fields, fayl=None):
    url = f"https://api.telegram.org/bot{os.environ['BOT_TOKEN']}/{method}"
    b = "----qoramozor"
    qism = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()]
    if fayl:
        nom, yol = fayl
        with open(yol, "rb") as f:
            qism.append(f'--{b}\r\nContent-Disposition: form-data; name="{nom}"; filename="{os.path.basename(yol)}"\r\n\r\n'.encode() + f.read() + b"\r\n")
    qism.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request(url, data=b"".join(qism), headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=180) as r:
        javob = json.load(r)
    print(method, javob.get("ok"))
    return javob


def chat():
    return os.environ.get("TEST_CHAT") or os.environ["CHANNEL"]


def izoh(yol):
    return open(yol, encoding="utf-8").read().strip() if os.path.exists(yol) else ""


def joyla(nom, vaqt):
    if nom in NOMLAR:
        matn = f"🕌 {NOMLAR[nom]} namozi vaqti kirdi — {vaqt:%H:%M}\n\nQoramozor jome masjidi, Bekobod"
        mp3 = os.path.join(HERE, "azon", f"{nom}.mp3")
        if not os.path.exists(mp3):
            mp3 = os.path.join(HERE, "azon", "azon.mp3")
        if os.path.exists(mp3):
            tg("sendAudio", {"chat_id": chat(), "caption": matn, "title": f"{NOMLAR[nom]} azoni", "performer": "Qoramozor jome masjidi"}, ("audio", mp3))
        else:
            tg("sendMessage", {"chat_id": chat(), "text": matn})
        return
    papka = os.path.join(HERE, "navbat", vaqt.date().isoformat())
    for kengaytma, method, maydon in ((".mp4", "sendVideo", "video"), (".jpg", "sendPhoto", "photo"), (".png", "sendPhoto", "photo")):
        yol = os.path.join(papka, nom + kengaytma)
        if os.path.exists(yol):
            qosh = {"supports_streaming": "true"} if maydon == "video" else {}
            tg(method, {"chat_id": chat(), "caption": izoh(os.path.join(papka, nom + ".txt")), **qosh}, (maydon, yol))
            return
    print("navbatda yo'q:", papka, nom)


def slot_boshi(hozir):
    """Ishga tushish rejalashtirilgan :07 yoki :37 slotini topadi (GitHub kechikishini hisobga olib)."""
    t = hozir.replace(second=0, microsecond=0)
    daq = (t.minute - 7) % 30
    return t - timedelta(minutes=daq)


def avtomatik():
    hozir = datetime.now(TZ)
    slot = slot_boshi(hozir)
    bosh, oxir = slot + timedelta(minutes=OYNA_BOSHI), slot + timedelta(minutes=OYNA_BOSHI + OYNA)
    navbat = []
    for kun in {bosh.date(), oxir.date()}:
        navbat += [(v, n) for n, v in kun_postlari(kun).items() if bosh <= v < oxir]
    print("slot", slot.strftime("%H:%M"), "oyna", bosh.strftime("%H:%M"), "-", oxir.strftime("%H:%M"), "postlar", [(n, v.strftime("%H:%M")) for v, n in navbat])
    for vaqt, nom in sorted(navbat):
        kut = (vaqt - datetime.now(TZ)).total_seconds()
        if kut > 0:
            time.sleep(kut)
        joyla(nom, vaqt)


if __name__ == "__main__":
    buyruq = sys.argv[1] if len(sys.argv) > 1 else "avtomatik"
    if buyruq == "vaqtlar":
        for n, v in sorted(kun_postlari(datetime.now(TZ).date()).items(), key=lambda x: x[1]):
            print(f"{n:8} {v:%H:%M}")
    elif buyruq == "sinov":
        joyla(sys.argv[2], datetime.now(TZ))
    elif not os.environ.get("BOT_TOKEN"):
        print("BOT_TOKEN hali qo'shilmagan, hech narsa yuborilmadi")
    else:
        avtomatik()
