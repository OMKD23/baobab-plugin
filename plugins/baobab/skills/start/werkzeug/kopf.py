# Branding in jedem Reel: oben links das Logo als runder Stempel, oben rechts ein kurzer Schriftzug.
# Wird von reel.py, story.py und aufnehmen.py benutzt. Liest mein-setup.json (label, absender, logo, farben).
import json, os
from PIL import Image, ImageDraw, ImageFilter
from titelbild import schrift

W, H = 1080, 1920
RAND, MITTE_Y, D = 56, 226, 132  # Seitenrand, Höhe der Kopfzeile, Durchmesser des Stempels
LABEL_MAX = 24


def hell(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def label_kurz(text):
    text = " ".join((text or "").split())
    if len(text) <= LABEL_MAX:
        return text
    kurz = text[:LABEL_MAX + 1]
    woerter = (kurz.rsplit(" ", 1)[0] if " " in kurz else text[:LABEL_MAX]).split()
    while len(woerter) > 1 and woerter[-1].lower() in ("für", "in", "und", "der", "die", "das", "mit", "von", "im", "&", "-", "|", "·"):
        woerter.pop()
    return " ".join(woerter).rstrip(" ,.|·")


def stempel(logo_pfad, name, akzent):
    s = 4  # vierfach zeichnen und verkleinern, damit der Rand glatt ist
    g = D * s
    logo = Image.open(logo_pfad).convert("RGBA") if logo_pfad else None
    grund, rand_nr = (255, 248, 236), 6 * s
    if logo is not None:
        alpha = logo.getchannel("A")
        if alpha.getextrema()[0] < 250:  # freigestelltes Logo
            logo = logo.crop(alpha.getbbox() or (0, 0, *logo.size))
            klein = logo.resize((32, 32))
            sichtbar = [p for p in klein.getdata() if p[3] > 128]
            if sichtbar and sum(hell(p) > 170 for p in sichtbar) / len(sichtbar) > 0.35:
                grund = (22, 26, 34)  # helles Logo auf dunklem Stempel
            kasten = int(g * 0.68)
        else:  # Logo mit eigenem Hintergrund: dessen Farbe füllt den Stempel
            grund = logo.getpixel((2, 2))[:3]
            kasten = int(g * 0.70)
        f = kasten / max(logo.size)
        logo = logo.resize((max(1, round(logo.width * f)), max(1, round(logo.height * f))), Image.LANCZOS)
    else:
        grund = akzent
    bild = Image.new("RGBA", (g, g), (0, 0, 0, 0)); d = ImageDraw.Draw(bild)
    d.ellipse([0, 0, g - 1, g - 1], fill=(*grund, 255), outline=(*akzent, 255), width=rand_nr)
    if logo is not None:
        bild.alpha_composite(logo, ((g - logo.width) // 2, (g - logo.height) // 2))
    else:
        kuerzel = "".join(w[0] for w in (name or "B").split()[:2]).upper()
        d.text((g // 2, g // 2), kuerzel, font=schrift(54 * s, 800), anchor="mm",
               fill=(20, 22, 28) if hell(akzent) > 140 else (255, 255, 255))
    d.ellipse([rand_nr + 3 * s, rand_nr + 3 * s, g - rand_nr - 3 * s, g - rand_nr - 3 * s], outline=(*akzent, 110), width=2 * s)
    return bild.resize((D, D), Image.LANCZOS)


def ebene(setup="mein-setup.json"):
    """Durchsichtiges Bild 1080x1920 mit Stempel und Schriftzug."""
    mein = {}
    if os.path.exists(setup):
        mein = json.load(open(setup, encoding="utf-8-sig"))
    hexa = (mein.get("farben") or {}).get("akzent", "#E88C30").lstrip("#")
    akzent = tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4))
    ordner = os.path.dirname(os.path.abspath(setup))
    logo = next((p for p in (os.path.join(ordner, x) for x in (mein.get("logo"), "marke/logo.png") if x) if os.path.isfile(p)), None)
    name = mein.get("absender", "")
    label = label_kurz(mein.get("label") or name)
    bild = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not mein:
        return bild
    schatten = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(schatten)
    ds.ellipse([RAND, MITTE_Y - D // 2 + 6, RAND + D, MITTE_Y + D // 2 + 6], fill=(0, 0, 0, 90))
    if label:
        groesse = 34; f = schrift(groesse, 700)
        while f.getlength(label) > W - 2 * RAND - D - 80 and groesse > 24:
            groesse -= 2; f = schrift(groesse, 700)
        x1 = W - RAND; x0 = x1 - int(f.getlength(label)) - 52
        ds.rounded_rectangle([x0, MITTE_Y - 24, x1, MITTE_Y + 36], 30, fill=(0, 0, 0, 80))
    bild.alpha_composite(schatten.filter(ImageFilter.GaussianBlur(10)))
    bild.alpha_composite(stempel(logo, name, akzent), (RAND, MITTE_Y - D // 2))
    if label:
        pille = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(pille)
        d.rounded_rectangle([x0, MITTE_Y - 30, x1, MITTE_Y + 30], 30, fill=(12, 14, 20, 205), outline=(*akzent, 255), width=3)
        d.text(((x0 + x1) // 2, MITTE_Y), label, font=f, fill=(255, 255, 255, 255), anchor="mm")
        bild.alpha_composite(pille)
    return bild


def stempeln(img, kopf):
    img.paste(kopf, (0, 0), kopf)
    return img
