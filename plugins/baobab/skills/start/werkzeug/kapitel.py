# Grafik-Stil "kapitel" (aus R3: Kapitel + Wortkästen + Figur). Jeder Satz ist ein Kapitel mit
# Kapitelzeile, großem Schlagwort, Karten und einer stehenden Figur, die gestikuliert.
# Die gesprochenen Wörter stehen als Zeile darunter, das gerade gesprochene Wort ist hinterlegt.
# Wird von story.py aufgerufen, nicht direkt.
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
GRUND, KARTE, LINIE, HELL, GRAU = (10, 13, 18), (44, 51, 60), (58, 66, 78), (236, 240, 244), (140, 150, 162)
SCHWER = ["C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/ariblk.ttf", "/System/Library/Fonts/Supplemental/Arial Black.ttf"]
FETT = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]
MONO = ["C:/Windows/Fonts/consola.ttf", "/System/Library/Fonts/Menlo.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
_fc = {}


def font(liste, g):
    k = (liste[0], g)
    if k not in _fc:
        for p in liste:
            try:
                _fc[k] = ImageFont.truetype(p, g); break
            except OSError:
                continue
        else:
            _fc[k] = ImageFont.load_default()
    return _fc[k]


def federn(k):
    k = max(0.0, min(1.0, k)); return 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2 if k < 1 else 1.0


def weich(k):
    k = max(0.0, min(1.0, k)); return k * k * (3 - 2 * k)


def grund(cache, ak):
    if "k_grund" not in cache:
        yy, xx = np.mgrid[0:H, 0:W].astype(float)
        img = np.zeros((H, W, 3)) + np.array(GRUND, float)
        oben = np.clip(1 - yy / H, 0, 1)[..., None]; img = img * (1 - 0.25 * oben) + np.array((25, 33, 43)) * 0.25 * oben
        glanz = np.exp(-(((xx - W / 2) / 520) ** 2 + ((yy - 1650) / 420) ** 2))[..., None]
        img = img + np.array(ak, float) * 0.16 * glanz
        rng = np.random.default_rng(5); bild = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(bild)
        cache["k_sterne"] = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1, 2.6), rng.uniform(0, 6.3)) for _ in range(140)]
        cache["k_grund"] = bild
    return cache["k_grund"].copy()


def sterne(d, t, cache):
    for x, y, r, ph in cache["k_sterne"]:
        a = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 1.7 + ph)); c = int(60 + 120 * a)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(c, c + 6, c + 12))


def aufpoppen(img, ebene, cx, cy, k):
    if k <= 0: return
    s = max(0.05, federn(k)); e = ebene.resize((max(1, int(ebene.width * s)), max(1, int(ebene.height * s))))
    img.paste(e, (int(cx - e.width / 2), int(cy - e.height / 2)), e)


def karte(label, text, ak, breite=None):
    fl, ft = font(MONO, 22), font(FETT, 40)
    dd = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    b = breite or int(max(dd.textlength(text, font=ft), dd.textlength(label, font=fl) * 1.3)) + 64
    e = Image.new("RGBA", (b + 30, 160), (0, 0, 0, 0)); d = ImageDraw.Draw(e)
    schatten = Image.new("RGBA", e.size, (0, 0, 0, 0)); ImageDraw.Draw(schatten).rounded_rectangle([12, 18, b + 18, 146], 22, fill=(0, 0, 0, 140))
    e.alpha_composite(schatten.filter(ImageFilter.GaussianBlur(9)))
    d.rounded_rectangle([12, 10, b + 12, 136], 22, fill=KARTE, outline=LINIE, width=2)
    d.text((40, 46), " ".join(label.upper()), font=fl, fill=GRAU, anchor="lm")
    d.text((40, 96), text, font=ft, fill=HELL, anchor="lm")
    return e


# ---------- Figur: stehend, Arme mit Ellbogen ----------
POSEN = {  # Winkel in Grad (0 = waagerecht nach außen, 90 = hoch, -90 = runter): (Oberarm, Unterarm) je Seite
    "ruhig": ((-75, -85), (-75, -85)),
    "zeigt": ((-75, -85), (25, 35)),
    "winkt": ((-75, -85), (50, 95)),
    "jubelt": ((60, 80), (60, 80)),
    "weist": ((10, 15), (-75, -85)),
    "zuckt": ((-30, 20), (-30, 20)),
}


def figur(d, cx, fuss_y, t, pose_alt, pose_neu, k, ak):
    k = weich(k); atem = 3 * math.sin(t * 2.0)
    winke = 14 * math.sin(t * 9) if pose_neu == "winkt" else 0
    def mix(a, b): return a + (b - a) * k
    hals_y = fuss_y - 470 + atem; hue_y = fuss_y - 250
    # Schatten / Glanz unter den Füßen
    d.ellipse([cx - 120, fuss_y - 14, cx + 120, fuss_y + 18], fill=(22, 60, 58))
    # Beine
    for s in (-1, 1):
        d.rounded_rectangle([cx + s * 38 - 26, hue_y - 10, cx + s * 38 + 26, fuss_y - 16], 14, fill=(52, 62, 84))
        d.rounded_rectangle([cx + s * 38 - 32, fuss_y - 30, cx + s * 38 + 36, fuss_y - 4], 10, fill=(214, 168, 108))
    # Oberkörper: Shirt + Latzhose
    d.rounded_rectangle([cx - 82, hals_y + 20, cx + 82, hue_y + 20], 40, fill=(242, 240, 232))
    d.rounded_rectangle([cx - 70, hals_y + 110, cx + 70, hue_y + 30], 22, fill=(70, 86, 120))
    for s in (-1, 1): d.line([cx + s * 48, hals_y + 110, cx + s * 58, hals_y + 26], fill=(70, 86, 120), width=16)
    d.rounded_rectangle([cx - 30, hals_y + 150, cx + 30, hals_y + 210], 8, fill=(58, 72, 102))
    d.line([cx - 14, hals_y + 160, cx - 14, hals_y + 190], fill=ak, width=6)
    # Arme
    for i, s in enumerate((-1, 1)):
        (o0, u0), (o1, u1) = POSEN.get(pose_alt, POSEN["ruhig"])[i], POSEN.get(pose_neu, POSEN["ruhig"])[i]
        ow, uw = math.radians(mix(o0, o1)), math.radians(mix(u0, u1) + (winke if i == 1 else 0))
        sx, sy = cx + s * 76, hals_y + 50
        ex, ey = sx + s * 120 * math.cos(ow), sy - 120 * math.sin(ow)
        hx, hy = ex + s * 110 * math.cos(uw), ey - 110 * math.sin(uw)
        d.line([sx, sy, ex, ey], fill=(242, 240, 232), width=34); d.ellipse([ex - 17, ey - 17, ex + 17, ey + 17], fill=(242, 240, 232))
        d.line([ex, ey, hx, hy], fill=(222, 170, 130), width=26); d.ellipse([hx - 18, hy - 18, hx + 18, hy + 18], fill=(222, 170, 130))
    # Kopf
    ky = hals_y - 70
    d.rectangle([cx - 16, ky + 50, cx + 16, hals_y + 26], fill=(222, 170, 130))
    d.ellipse([cx - 78, ky - 82, cx + 78, ky + 66], fill=(92, 58, 40))
    d.rounded_rectangle([cx - 80, ky - 30, cx + 80, ky + 120], 40, fill=(92, 58, 40))
    d.ellipse([cx - 60, ky - 62, cx + 60, ky + 66], fill=(232, 180, 140))
    d.chord([cx - 66, ky - 84, cx + 66, ky + 6], 180, 360, fill=(92, 58, 40))
    blinzeln = (t * 0.6) % 3.3 < 0.12
    for s in (-1, 1):
        if blinzeln: d.line([cx + s * 24 - 9, ky + 4, cx + s * 24 + 9, ky + 4], fill=(40, 30, 30), width=5)
        else: d.ellipse([cx + s * 24 - 8, ky - 6, cx + s * 24 + 8, ky + 12], fill=(40, 30, 30))
    d.arc([cx - 22, ky + 14, cx + 22, ky + 44], 20, 160, fill=(150, 60, 50), width=5)
    for s in (-1, 1): d.ellipse([cx + s * 40 - 10, ky + 16, cx + s * 40 + 10, ky + 30], fill=(240, 150, 140))


# ---------- Kapitel ----------
def zeichne(img, t, satz, si, n, t0, t_ende, gruppe, pose_alt, ak, cache, st):
    sz = satz.get("szene", {}); d = ImageDraw.Draw(img)
    img.paste(grund(cache, ak)); sterne(d, t, cache)
    # Kopf: Logo links, Absender rechts
    if st.get("logo") and __import__("os").path.exists(st["logo"]):
        if "k_logo" not in cache:
            lg = Image.open(st["logo"]).convert("RGBA"); f = 92 / max(lg.size); lg = lg.resize((int(lg.width * f), int(lg.height * f)))
            kachel = Image.new("RGBA", (112, 112), (0, 0, 0, 0)); ImageDraw.Draw(kachel).rounded_rectangle([0, 0, 111, 111], 24, fill=(30, 36, 44))
            kachel.paste(lg, ((112 - lg.width) // 2, (112 - lg.height) // 2), lg); cache["k_logo"] = kachel
        img.paste(cache["k_logo"], (64, 170), cache["k_logo"])
    if st.get("absender"): d.text((W - 64, 226), st["absender"], font=font(FETT, 36), fill=HELL, anchor="rm")
    # Kapitelzeile + Fortschritt
    titel = sz.get("kapitel", "")
    d.text((64, 330), f"{si + 1:02d}  /  {n:02d}   ·   " + " ".join(titel.upper()), font=font(MONO, 30), fill=HELL, anchor="lm")
    d.line([64, 372, W - 64, 372], fill=(38, 44, 54), width=3)
    anteil = (si + min(1.0, max(0.0, (t - t0) / max(0.1, t_ende - t0)))) / n
    d.line([64, 372, 64 + (W - 128) * anteil, 372], fill=ak, width=5)
    # Schlagwort + Unterzeile
    if sz.get("gross"):
        g = 200; f = font(SCHWER, g)
        while d.textlength(sz["gross"], font=f) > W - 120 and g > 60: g -= 8; f = font(SCHWER, g)
        e = Image.new("RGBA", (W, 280), (0, 0, 0, 0)); ImageDraw.Draw(e).text((W // 2, 140), sz["gross"], font=f, fill=ak, anchor="mm")
        aufpoppen(img, e, W // 2, 500, (t - t0) / 0.3)
    if sz.get("unter") and t >= t0 + 0.15:
        a = weich((t - t0 - 0.15) / 0.3); c = tuple(int(x * a + 20 * (1 - a)) for x in GRAU)
        d.text((W // 2, 622), " ".join(sz["unter"].upper()), font=font(MONO, 28), fill=c, anchor="mm")
    # Karten
    karten = sz.get("elemente", [])
    if karten:
        ks = [karte(c.get("label", ""), c["text"], ak, breite=None) for c in karten]
        if len(ks) <= 2:
            pos = [(W // 2 + (i - (len(ks) - 1) / 2) * 470, 790) for i in range(len(ks))]
            if len(ks) == 2 and sum(k.width for k in ks) > W - 80: pos = [(W // 2, 735), (W // 2, 860)]
        else:
            ks = [karte(c.get("label", ""), c["text"], ak, breite=390) for c in karten]
            pos = [(W // 2 + (-1 if i % 2 == 0 else 1) * 215, 735 + (i // 2) * 135) for i in range(len(ks))]
        for c, e, (px, py) in zip(karten, ks, pos):
            aufpoppen(img, e, px, py, (t - c["_t"]) / 0.3)
    # Gesprochene Wörter mit Kasten
    akzente = {"".join(ch for ch in w.lower() if ch.isalnum()) for w in sz.get("akzent", [])}
    y_wort = 960 if not (karten and len(karten) > 2) else 1018
    if gruppe:
        wortzeile_y(img, d, t, gruppe, ak, akzente, y_wort)
    # Figur
    pose = sz.get("pose", "ruhig"); pt = sz.get("_pose_t", t0)
    figur(d, W // 2, 1720, t, pose_alt if t < pt + 0.35 else pose, pose, (t - pt) / 0.35 if t >= pt else 0.0, ak)


def wortzeile_y(img, d, t, gruppe, ak, akzente, y):
    f = font(SCHWER, 76); woerter = gruppe["woerter"]
    breiten = [d.textlength(w["wort"], font=f) for w in woerter]; abst = 30
    while sum(breiten) + abst * (len(woerter) - 1) > W - 100:
        f = font(SCHWER, int(f.size * 0.9)); breiten = [d.textlength(w["wort"], font=f) for w in woerter]
    x = (W - sum(breiten) - abst * (len(woerter) - 1)) / 2
    gesagt = [i for i, w in enumerate(woerter) if w["t"] <= t + 0.02]
    letzt = gesagt[-1] if gesagt else -1
    for i, (w, b) in enumerate(zip(woerter, breiten)):
        if i > letzt: x += b + abst; continue
        k = (t - w["t"]) / 0.18
        sauber = "".join(c for c in w["wort"].lower() if c.isalnum())
        e = Image.new("RGBA", (int(b) + 40, 140), (0, 0, 0, 0)); de = ImageDraw.Draw(e)
        if i == letzt:
            de.rounded_rectangle([4, 16, b + 36, 124], 16, fill=ak); farbe = GRUND
        else:
            farbe = ak if sauber in akzente else HELL
        de.text((20, 70), w["wort"], font=f, fill=farbe, anchor="lm")
        aufpoppen(img, e, x + b / 2, y, k)
        x += b + abst
