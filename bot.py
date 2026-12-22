"""Qoramozor jome masjidi (Bekobod) Telegram kanali uchun avtomatik postlar.

GitHub Actions `python bot.py` ni ishga tushiradi: u ~5 soat 40 daqiqa davomida har bir postni aniq vaqtida
joylaydi, holat.json ga oxirgi postni yozadi va o'zini qayta ishga tushiradi (takroriy post bo'lmaydi).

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


HOLAT = os.path.join(HERE, "holat.json")
ISH_VAQTI = timedelta(hours=5, minutes=40)   # bitta ishga tushish shuncha ishlaydi, keyin o'zini qayta ishga tushiradi
KECHIKISH = timedelta(minutes=20)            # bundan ko'p kechikkan post yuborilmaydi


def holat_oqi():
    try:
        return datetime.fromisoformat(json.load(open(HOLAT))["oxirgi"])
    except Exception:
        return None


def holat_yoz(vaqt):
    json.dump({"oxirgi": vaqt.isoformat()}, open(HOLAT, "w"))
    if os.environ.get("GITHUB_ACTIONS"):
        os.system(f'git add holat.json && git commit -qm "post: {vaqt:%Y-%m-%d %H:%M}" && '
                  'for i in 1 2 3; do git pull -q --rebase && git push -q && break; sleep 5; done')


def keyingi(oxirgi):
    hozir = datetime.now(TZ)
    chegara = max(oxirgi or hozir, hozir - KECHIKISH)
    royxat = []
    for kun in (hozir.date(), hozir.date() + timedelta(days=1)):
        royxat += [(v, n) for n, v in kun_postlari(kun).items() if v > chegara]
    return min(royxat) if royxat else None


def avtomatik():
    tugash = datetime.now(TZ) + ISH_VAQTI
    oxirgi = holat_oqi()
    while True:
        nav = keyingi(oxirgi)
        print("keyingi:", nav and (nav[1], nav[0].strftime("%d %H:%M")), flush=True)
        if not nav or nav[0] > tugash:
            break
        kut = (nav[0] - datetime.now(TZ)).total_seconds()
        if kut > 0:
            time.sleep(kut)
        try:
            joyla(nav[1], nav[0])
        except Exception as e:
            print("xato:", e, flush=True)
        oxirgi = nav[0]
        holat_yoz(oxirgi)
    qoldi = (tugash - datetime.now(TZ)).total_seconds()
    if qoldi > 0:
        time.sleep(qoldi)
    if os.environ.get("GITHUB_ACTIONS"):
        os.system("gh workflow run postlar.yml")   # navbatdagi ishga tushish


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
