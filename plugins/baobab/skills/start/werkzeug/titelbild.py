# Baobab-Titelbild: aus deinem Hook wird ein Titelbild (PNG, 1080x1920) im Stil "Schlagzeile Variante D".
# Aufruf:
#   python werkzeug/titelbild.py --zeilen "WO LERNST DU KI|MIT LEUTEN WIE DIR?" --akzent KI --aus fertig/titelbild.png
#   optional: --foto eingang/bild-1.png  --dach "KI-ELEFANTEN-CLUB"  --logo logo.png  --setup mein-setup.json
# Regeln:
#   - 2 bis 4 Zeilen, Großbuchstaben, Schrift Inter 800 (liegt als Inter-Variable.ttf neben dieser Datei), sonst Segoe UI / Arial fett
#   - Startgröße 109 px, wird in 2-px-Schritten bis 71 px verkleinert, bis die breiteste Zeile in 962 px passt
#   - passt es nicht, bricht das Werkzeug anders um (bis 4 Zeilen); klappt auch das nicht, meldet es das und schneidet NIE ab
#   - genau ein Akzentwort in der Akzentfarbe, in einer Zeile mit mindestens 2 Wörtern
#   - letzte Zeile endet bei y = 1420, darunter liegt im Feed die Bedienung
#   - ohne Foto: dunkler Verlauf in den Markenfarben
import argparse, json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1080, 1920
START, MINIMUM, SCHRITT = 109, 71, 2
RAND = 59                      # links und rechts, also 962 px Platz
ENDE_Y = 1420
LAUFWEITE, DURCHSCHUSS = -0.04, 1.06
HIER = os.path.dirname(os.path.abspath(__file__))
STANDARD = {"hintergrund": "#121622", "text": "#F5F2EB", "akzent": "#E88C30", "absender": ""}
FETT = ["C:/Windows/Fonts/segoeuib.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf", "DejaVuSans-Bold.ttf"]


def farbe(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def schrift(groesse, gewicht=800):
    inter = os.path.join(HIER, "Inter-Variable.ttf")
    if os.path.exists(inter):
        try:
            f = ImageFont.truetype(inter, groesse)
            try:
                achsen = f.get_variation_axes()  # Inter hat zwei: Schriftgröße (opsz) und Gewicht
                f.set_variation_by_axes([gewicht if b"eight" in x["name"] else min(max(groesse / 3, x["minimum"]), x["maximum"]) for x in achsen])
            except Exception:
                pass
            return f
        except OSError:
            pass
    for p in FETT:
        try:
            return ImageFont.truetype(p, groesse)
        except OSError:
            continue
    return ImageFont.load_default(groesse)


def breite(f, text, groesse, lauf=LAUFWEITE):
    # Zeichen für Zeichen mit Laufweite (Näherung ohne Kerning)
    return sum(f.getlength(c) for c in text) + lauf * groesse * (len(text) - 1)


def zeichne(d, x, y, text, f, groesse, fill, lauf=LAUFWEITE):
    for c in text:
        d.text((x, y), c, font=f, fill=fill)
        x += f.getlength(c) + lauf * groesse


def passt(zeilen):
    """Größte Größe zwischen START und MINIMUM, bei der alle Zeilen in die Breite passen, sonst None."""
    for g in range(START, MINIMUM - 1, -SCHRITT):
        f = schrift(g)
        if max(breite(f, z, g) for z in zeilen) <= W - 2 * RAND:
            return g, f
    g = MINIMUM; f = schrift(g)
    return (g, f) if max(breite(f, z, g) for z in zeilen) <= W - 2 * RAND else None


def umbrechen(woerter, maxzeilen=4):
    """Bricht alle Wörter bei MINIMUM so um, dass es in 2 bis maxzeilen Zeilen passt, möglichst ausgeglichen."""
    f = schrift(MINIMUM); frei = W - 2 * RAND
    for n in range(2, maxzeilen + 1):
        ziel = sum(breite(f, w, MINIMUM) for w in woerter) / n
        zeilen, z = [], ""
        for w in woerter:
            t = (z + " " + w).strip()
            if z and breite(f, t, MINIMUM) > max(frei * 0.98 if n == maxzeilen else ziel * 1.15, 1):
                zeilen.append(z); z = w
            else:
                z = t
        zeilen.append(z)
        if len(zeilen) <= maxzeilen and max(breite(f, q, MINIMUM) for q in zeilen) <= frei:
            return zeilen
    return None


def akzent_ort(zeilen, wort):
    """(zeile, wortnummer) des Akzentworts; die Zeile braucht mindestens 2 Wörter."""
    if wort:
        for zi, z in enumerate(zeilen):
            ws = z.split()
            for wi, w in enumerate(ws):
                if w.strip(".,!?:;").upper() == wort.strip(".,!?:;").upper() and len(ws) >= 2:
                    return zi, wi
        sys.exit(f"Das Akzentwort „{wort}“ steht nicht in einer Zeile mit mindestens 2 Wörtern.")
    for zi in range(len(zeilen) - 1, -1, -1):
        ws = zeilen[zi].split()
        if len(ws) >= 2:
            return zi, len(ws) - 1
    sys.exit("Keine Zeile mit mindestens 2 Wörtern, ein Akzentwort ist so nicht möglich.")


def hintergrund(foto, st):
    if foto:
        img = ImageOps.fit(Image.open(foto).convert("RGB"), (W, H), Image.LANCZOS, centering=(0.5, 0.35))
    else:
        bg = np.array(farbe(st["hintergrund"]), np.float32); ak = np.array(farbe(st["akzent"]), np.float32)
        k = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        arr = bg + ak * 0.16 * k  # nach unten ein Hauch Akzent
        img = Image.fromarray(np.clip(np.broadcast_to(arr, (H, W, 3)), 0, 255).astype(np.uint8))
    a = np.asarray(img, np.float32)
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    unten = np.clip((y - 0.38) / 0.62, 0, 1) ** 1.3 * 0.86 if foto else np.clip((y - 0.5) / 0.5, 0, 1) * 0.35
    oben = np.clip(1 - y / 0.16, 0, 1) * 0.55
    dunkel = np.clip(unten + oben, 0, 0.92)
    return Image.fromarray((a * (1 - dunkel)).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zeilen", required=True, help="Hook-Zeilen, getrennt mit | (2 bis 4)")
    ap.add_argument("--akzent", default=""); ap.add_argument("--dach", default="")
    ap.add_argument("--foto", default=""); ap.add_argument("--logo", default="")
    ap.add_argument("--aus", required=True); ap.add_argument("--setup", default="mein-setup.json")
    a = ap.parse_args()
    st = dict(STANDARD)
    if os.path.exists(a.setup):
        s = json.load(open(a.setup, encoding="utf-8")); st.update(s.get("farben", {})); st["absender"] = s.get("absender", "")
    zeilen = [z.strip().upper() for z in a.zeilen.split("|") if z.strip()]
    if not 2 <= len(zeilen) <= 4:
        sys.exit("Bitte 2 bis 4 Zeilen angeben, getrennt mit |.")
    gefunden = passt(zeilen); hinweis = ""
    if not gefunden:
        neu = umbrechen(" ".join(zeilen).split())
        if not neu: sys.exit("Zu lang: Der Hook passt auch bei der kleinsten Größe (71 px) nicht in 4 Zeilen. Bitte kürzen.")
        zeilen = neu; gefunden = passt(zeilen)
        if not gefunden: sys.exit("Zu lang: Eine Zeile ist auch bei 71 px zu breit. Bitte kürzen.")
        hinweis = "anders umgebrochen"
    g, f = gefunden
    zi_a, wi_a = akzent_ort(zeilen, a.akzent.strip())
    fg, ak = farbe(st["text"]), farbe(st["akzent"])
    img = hintergrund(a.foto or None, st); d = ImageDraw.Draw(img)
    zh = round(g * DURCHSCHUSS); y0 = ENDE_Y - zh * len(zeilen)
    for zi, z in enumerate(zeilen):
        x = RAND  # linksbündig am Rand
        y = y0 + zi * zh
        if zi == zi_a:
            ws = z.split()
            for wi, w in enumerate(ws):
                zeichne(d, x, y, w, f, g, ak if wi == wi_a else fg)
                x += breite(f, w + " ", g) + LAUFWEITE * g
        else:
            zeichne(d, x, y, z, f, g, fg)
    if a.dach:
        gd = round(W * 0.030); fd = schrift(gd, 700)
        zeichne(d, RAND, y0 - round(W * 0.060) - gd, a.dach.upper(), fd, gd, ak, 0.06)
    if a.logo and os.path.exists(a.logo):
        lg = Image.open(a.logo).convert("RGBA").resize((104, 104)); m = Image.new("L", (104, 104), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, 103, 103], 24, fill=255)
        plate = Image.new("RGBA", (104, 104), (33, 33, 33, 255)); plate.alpha_composite(lg)
        img.paste(plate.convert("RGB"), (64, 84), m)
    if st.get("absender"):
        fa = schrift(34, 600); t = st["absender"]; b = fa.getlength(t)
        d.rounded_rectangle([1016 - b - 28, 84, 1016 + 4, 84 + 56], 28, fill=(15, 20, 26))
        d.text((1016 - b - 10, 112), t, font=fa, fill=(240, 240, 240), anchor="lm")
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
    img.save(a.aus)
    print(json.dumps({"datei": a.aus, "groesse_px": g, "zeilen": zeilen, "hinweis": hinweis or "ok"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
