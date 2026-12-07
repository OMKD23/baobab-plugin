# Grafik-Stil "figur" (Kleine Figur-Geschichte, aus R1): eine flache Figur am Schreibtisch,
# Requisiten springen genau beim gesprochenen Wort ins Bild, das Gesicht wechselt je Satz.
# Wird von story.py aufgerufen, nicht direkt.
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
CREME, TINTE, LINIE = (243, 238, 223), (42, 42, 51), (60, 58, 70)
TEAL, KORALLE, GOLD, GRAU = (45, 180, 160), (224, 96, 63), (247, 181, 56), (205, 200, 188)
HAND = ["C:/Windows/Fonts/segoeprb.ttf", "C:/Windows/Fonts/segoepr.ttf", "/System/Library/Fonts/Supplemental/Chalkboard.ttc",
        "C:/Windows/Fonts/seguisb.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
_fc = {}


def hand(g):
    if g not in _fc:
        for p in HAND:
            try:
                _fc[g] = ImageFont.truetype(p, g); break
            except OSError:
                continue
        else:
            _fc[g] = ImageFont.load_default()
    return _fc[g]


def federn(k):
    k = max(0.0, min(1.0, k)); return 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2 if k < 1 else 1.0


def umbrechen(d, text, f, breite):
    zeilen, z = [], ""
    for w in text.split():
        if z and d.textlength(z + " " + w, font=f) > breite: zeilen.append(z); z = w
        else: z = (z + " " + w).strip()
    return zeilen + ([z] if z else [])


def aufpoppen(img, ebene, cx, cy, k):
    """Ebene (RGBA) mit Überschwingen um (cx, cy) einblenden."""
    if k <= 0: return
    s = max(0.05, federn(k)); e = ebene.resize((max(1, int(ebene.width * s)), max(1, int(ebene.height * s))))
    img.paste(e, (int(cx - e.width / 2), int(cy - e.height / 2)), e)


def leinwand(b, h):
    e = Image.new("RGBA", (b, h), (0, 0, 0, 0)); return e, ImageDraw.Draw(e)


# ---------- Figur ----------
def figur(d, cx, cy, t, gesicht, haar=(92, 58, 40), shirt=TEAL, steht=False):
    bob = 4 * np.sin(t * 2.2)
    kopf_y = cy - 160 + bob
    # Körper
    d.rounded_rectangle([cx - 85, cy - 70 + bob, cx + 85, cy + 130], 60, fill=shirt, outline=LINIE, width=5)
    if steht:
        d.rectangle([cx - 60, cy + 125, cx - 15, cy + 300], fill=(70, 80, 110), outline=LINIE, width=4)
        d.rectangle([cx + 15, cy + 125, cx + 60, cy + 300], fill=(70, 80, 110), outline=LINIE, width=4)
    # Haar hinten, Kopf, Haar vorne (Dutt)
    d.ellipse([cx - 98, kopf_y - 100, cx + 98, kopf_y + 80], fill=haar, outline=LINIE, width=5)
    d.ellipse([cx - 82, kopf_y - 82, cx + 82, kopf_y + 82], fill=(250, 214, 180), outline=LINIE, width=5)
    d.chord([cx - 86, kopf_y - 92, cx + 86, kopf_y + 20], 180, 360, fill=haar)
    d.ellipse([cx - 40, kopf_y - 150, cx + 40, kopf_y - 80], fill=haar, outline=LINIE, width=5)
    # Augen
    blinzeln = (t * 0.7) % 3.0 < 0.12
    ex, ey = 32, kopf_y + 8
    if gesicht == "muede" or blinzeln:
        for s in (-1, 1): d.line([cx + s * ex - 14, ey, cx + s * ex + 14, ey], fill=TINTE, width=6)
    elif gesicht == "schock":
        for s in (-1, 1): d.ellipse([cx + s * ex - 16, ey - 18, cx + s * ex + 16, ey + 18], fill="white", outline=TINTE, width=5); d.ellipse([cx + s * ex - 6, ey - 6, cx + s * ex + 6, ey + 6], fill=TINTE)
    else:
        for s in (-1, 1): d.ellipse([cx + s * ex - 10, ey - 12, cx + s * ex + 10, ey + 12], fill=TINTE)
    if gesicht in ("traurig", "denkt"):
        for s in (-1, 1): d.line([cx + s * ex - 16, ey - 30 + (s * 6 if gesicht == "traurig" else 0), cx + s * ex + 16, ey - 30 - (s * 6 if gesicht == "traurig" else 0)], fill=TINTE, width=5)
    # Mund
    my = kopf_y + 48
    if gesicht == "froh": d.arc([cx - 30, my - 30, cx + 30, my + 12], 20, 160, fill=TINTE, width=6)
    elif gesicht == "traurig": d.arc([cx - 26, my - 2, cx + 26, my + 30], 200, 340, fill=TINTE, width=6)
    elif gesicht == "schock": d.ellipse([cx - 14, my - 14, cx + 14, my + 18], fill=TINTE)
    else: d.line([cx - 20, my, cx + 20, my], fill=TINTE, width=6)
    # Wangen
    for s in (-1, 1): d.ellipse([cx + s * 55 - 14, ey + 22, cx + s * 55 + 14, ey + 38], fill=(244, 170, 160))
    return kopf_y


def tisch(d):
    d.rectangle([60, 1250, 1020, 1280], fill=(196, 140, 84), outline=LINIE, width=5)
    for x in (110, 950): d.rectangle([x, 1280, x + 26, 1500], fill=(176, 122, 70), outline=LINIE, width=4)
    d.rounded_rectangle([140, 1205, 205, 1250], 8, fill="white", outline=LINIE, width=4)  # Tasse


def bildschirm(d, text, k):
    d.rounded_rectangle([540, 960, 900, 1185], 18, fill=(60, 64, 90), outline=LINIE, width=6)
    d.rectangle([700, 1185, 740, 1250], fill=(60, 64, 90)); d.rectangle([650, 1240, 790, 1252], fill=(60, 64, 90))
    d.rounded_rectangle([558, 978, 882, 1167], 10, fill=(232, 238, 250))
    if text and k > 0:
        f = hand(34); zeilen = []
        for z in text.split("|"): zeilen += umbrechen(d, z, f, 290)
        y = 1072 - 22 * (len(zeilen) - 1)
        for z in zeilen:
            d.text((720, y), z, font=f, fill=TINTE if k >= 1 else (120, 120, 140), anchor="mm"); y += 44


# ---------- Requisiten ----------
def kalender(img, t, te, ende):
    e, d = leinwand(440, 400)
    d.rounded_rectangle([4, 4, 436, 396], 20, fill="white", outline=LINIE, width=5)
    d.rectangle([4, 4, 436, 70], fill=KORALLE); d.text((220, 38), "Termine", font=hand(40), fill="white", anchor="mm")
    n = 0
    for r in range(4):
        for c in range(4):
            x, y = 30 + c * 100, 95 + r * 74
            d.rounded_rectangle([x, y, x + 80, y + 56], 10, fill=GRAU)
            weg = te + 0.2 + 0.06 * n  # Termine verschwinden nacheinander
            if t < weg: d.rounded_rectangle([x, y, x + 80, y + 56], 10, fill=TEAL)
            n += 1
    aufpoppen(img, e, 780, 690, (t - te) / 0.35)


def schild(img, t, te, text):
    f = hand(46); e, d = leinwand(470, 170)
    d.rounded_rectangle([4, 4, 466, 166], 24, fill="white", outline=LINIE, width=5)
    zs = umbrechen(d, text, f, 420); y = 85 - 28 * (len(zs) - 1)
    for z in zs: d.text((235, y), z, font=f, fill=TEAL, anchor="mm"); y += 56
    aufpoppen(img, e, 760, 560, (t - te) / 0.35)


def woche(img, t, te, t2):
    e, d = leinwand(470, 360); f = hand(30)
    d.rounded_rectangle([4, 4, 466, 356], 20, fill="white", outline=LINIE, width=5)
    tage = "Mo Di Mi Do Fr Sa So".split()
    for i, tg in enumerate(tage):
        for r in range(2):
            x, y = 22 + i * 63, 60 + r * 150
            if r == 0: d.text((x + 28, 36), tg, font=f, fill=TINTE, anchor="mm")
            d.rounded_rectangle([x, y, x + 56, y + 110], 10, fill=(240, 240, 240), outline=GRAU, width=3)
            if r == 0 and t >= te + 0.12 * i:
                d.line([x + 12, y + 58, x + 26, y + 76, x + 46, y + 34], fill=TEAL, width=8)
            if r == 1 and i == 0 and t2 is not None and t >= t2:
                d.rounded_rectangle([x, y, x + 56, y + 110], 10, fill=KORALLE)
                d.line([x + 14, y + 36, x + 42, y + 74], fill="white", width=7); d.line([x + 42, y + 36, x + 14, y + 74], fill="white", width=7)
    aufpoppen(img, e, 760, 690, (t - te) / 0.35)


def blase(img, t, te, text, cx, cy, links=False):
    f = hand(40); dd = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    zs = umbrechen(dd, text, f, 380); b = int(max(dd.textlength(z, font=f) for z in zs)) + 70; h = 60 * len(zs) + 60
    e, d = leinwand(b + 10, h + 50)
    d.rounded_rectangle([4, 4, b, h], 34, fill="white", outline=LINIE, width=5)
    sx = 60 if not links else b - 60
    d.polygon([(sx - 18, h - 3), (sx + 18, h - 3), (sx + (-30 if links else 30), h + 42)], fill="white", outline=LINIE)
    d.line([sx - 16, h - 3, sx + 16, h - 3], fill="white", width=8)
    y = 34 + 30
    for z in zs: d.text((b // 2, y), z, font=f, fill=TINTE, anchor="mm"); y += 60
    aufpoppen(img, e, cx, cy, (t - te) / 0.3)


def ab_karten(img, t, ab, ab_zeit, ak):
    d = ImageDraw.Draw(img); f = hand(40)
    for i, (buch, txt) in enumerate((("A", ab["a"]), ("B", ab["b"]))):
        te = ab_zeit[i]
        if te is None or t < te: continue
        e, dd = leinwand(940, 200)
        dd.rounded_rectangle([4, 4, 936, 196], 26, fill="white", outline=ak, width=7)
        dd.text((70, 100), buch, font=hand(90), fill=ak, anchor="mm")
        zs = umbrechen(dd, txt, f, 760); y = 100 - 26 * (len(zs) - 1)
        for z in zs: dd.text((140, y), z, font=f, fill=TINTE, anchor="lm"); y += 52
        aufpoppen(img, e, W // 2, 480 + i * 215, (t - te) / 0.3)


def zeichne(img, t, satz, t0, ab_zeit, ak):
    """Ein Bild der Figur-Geschichte. satz["szene"] beschreibt Titel, Gesicht, Bildschirm, Requisiten."""
    sz = satz.get("szene", {}); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, H], fill=CREME)
    d.line([60, 1000, 1020, 1000], fill=(226, 219, 200), width=4)  # Wandkante
    if sz.get("titel"):
        k = min(1.0, max(0.0, (t - t0) / 0.3))
        d.text((W // 2, 330), sz["titel"], font=hand(70), fill=tuple(int(c * k + 243 * (1 - k)) for c in TINTE), anchor="mm")
    el = {e["typ"]: e for e in sz.get("elemente", [])}
    tisch(d)
    bs = el.get("bildschirm"); bildschirm(d, bs["text"] if bs else "", (t - bs["_t"]) / 0.3 if bs else 0)
    figur(d, 330, 1120, t, sz.get("gesicht", "froh"))
    if "patientin" in el:
        e = el["patientin"]
        if t >= e["_t"]:
            dx = int((1 - min(1, (t - e["_t"]) / 0.4)) ** 2 * 400)
            figur(d, 955 + dx, 1020, t + 1.3, "froh", haar=(200, 160, 90), shirt=KORALLE, steht=True)
    if "kalender" in el: kalender(img, t, el["kalender"]["_t"], None)
    if "schild" in el: schild(img, t, el["schild"]["_t"], el["schild"]["text"])
    if "woche" in el: woche(img, t, el["woche"]["_t"], el["woche2"]["_t"] if "woche2" in el else None)
    if "blase" in el:
        e = el["blase"]
        if e.get("wer") == "patientin": blase(img, t, e["_t"], e["text"], 700, 640, links=True)
        else: blase(img, t, e["_t"], e["text"], 420, 760)
    if satz.get("ab"): ab_karten(img, t, satz["ab"], ab_zeit, ak)
    # Band unten für Untertitel
    d.rectangle([0, 1540, W, 1780], fill=(232, 225, 206))
