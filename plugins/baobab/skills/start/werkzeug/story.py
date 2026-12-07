# Baobab-Story: ein Teil einer Story-Staffel (3 Teile) als Reel mit Ton.
# Aufruf:  python werkzeug/story.py --audio eingang/teil1.m4a --story eingang/teil1.json --aus fertig/teil1.mp4 [--titelbild bild.png]
# Was passiert:
#   - Pausen in der Stimme werden gekürzt (über 0,15 s auf 0,08 s), nur nach dem Cliffhanger bleibt eine Kunstpause (0,5 s)
#   - Satz 1 steht groß als Hook im ersten Bild, danach Untertitel in Wortgruppen (1 bis 3 Wörter)
#   - etwa alle 1,5 s ein neuer Bildausschnitt mit leisem Wusch, Klick bei neuem Satz, Schlag in der Kunstpause, Ding bei der A/B-Frage
#   - am Ende die A/B-Karte, oben "Teil X von 3"
import argparse, json, os, re, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel import ff, dauer, schrift, farbe, lese_wav, wusch, klick, umbruch, SCHRIFT_FETT, SCHRIFT_NORMAL, STANDARD

W, H, FPS, SR = 1080, 1920, 30, 44100
VORLAUF, LUECKE, KUNSTPAUSE, NACHLAUF = 0.5, 0.08, 0.5, 1.2
EMOJI = ["C:/Windows/Fonts/seguiemj.ttf", "/System/Library/Fonts/Apple Color Emoji.ttc"]
FUELLWORT = {"der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "einem", "einer", "und", "oder", "aber",
             "in", "im", "an", "am", "auf", "mit", "von", "vom", "zu", "zum", "zur", "für", "über", "unter", "nach",
             "bei", "aus", "um", "als", "wie", "dass", "sein", "seinem", "seinen", "seine", "ihr", "ihre", "ihrem", "nicht"}


# ---------- Ton ----------
def sprachstuecke(x):
    """Sprechstücke (Start, Ende in s) über Lautstärke in 10-ms-Fenstern, Lücken unter 0,15 s zählen als Sprache."""
    n = int(SR * 0.01); fenster = len(x) // n
    rms = np.sqrt(np.mean(x[:fenster * n].reshape(fenster, n) ** 2, axis=1) + 1e-12)
    laut = 20 * np.log10(rms) > -40
    stuecke, i = [], 0
    while i < fenster:
        if laut[i]:
            j = i
            while j < fenster and laut[j]: j += 1
            stuecke.append([i * 0.01, j * 0.01]); i = j
        else:
            i += 1
    zusammen = []
    for s, e in stuecke:
        if zusammen and s - zusammen[-1][1] < 0.15: zusammen[-1][1] = e
        else: zusammen.append([s, e])
    zusammen = [[max(0, s - 0.03), min(len(x) / SR, e + 0.03)] for s, e in zusammen if e - s > 0.06]
    if not zusammen: sys.exit("In der Aufnahme ist keine Stimme zu hören. Bitte lauter und näher am Handy aufnehmen.")
    return zusammen


def norm(w):
    return re.sub(r"[^0-9a-zäöüß]", "", w.lower())


def whisper_zeiten(roh, woerter):
    """Echte Wortzeiten mit faster-whisper (falls installiert), an unseren Text angeglichen. Sonst None."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    import difflib
    try:
        m = WhisperModel(os.environ.get("BAOBAB_WHISPER", "base"), device="cpu", compute_type="int8")
        segs, _ = m.transcribe(roh, language="de", word_timestamps=True)
        erkannt = [(norm(w.word), w.start) for s in segs for w in s.words if norm(w.word)]
    except Exception as e:  # Modell nicht ladbar oder Aufnahme nicht lesbar: dann schaetzen
        print(f"Hinweis: Genaue Untertitel gingen nicht ({type(e).__name__}), ich schaetze die Zeiten.", file=sys.stderr)
        return None
    if not erkannt: return None
    unsere = [norm(w) for w in woerter]
    zeiten = [None] * len(unsere)
    sm = difflib.SequenceMatcher(a=unsere, b=[e[0] for e in erkannt], autojunk=False)
    for blk in sm.get_matching_blocks():
        for j in range(blk.size): zeiten[blk.a + j] = erkannt[blk.b + j][1]
    treffer = sum(z is not None for z in zeiten) / len(zeiten)
    if treffer < 0.5: return None  # Text passt nicht zur Aufnahme
    bekannte = [(i, z) for i, z in enumerate(zeiten) if z is not None]
    for i in range(len(zeiten)):  # Lücken linear auffüllen
        if zeiten[i] is None:
            vor = max((b for b in bekannte if b[0] < i), default=None, key=lambda b: b[0])
            nach = min((b for b in bekannte if b[0] > i), default=None, key=lambda b: b[0])
            if vor and nach: zeiten[i] = vor[1] + (nach[1] - vor[1]) * (i - vor[0]) / (nach[0] - vor[0])
            else: zeiten[i] = (vor or nach)[1]
    return zeiten, treffer


def zeitplan(story, stuecke, roh):
    """Wortzeiten in der Original-Aufnahme: zuerst Whisper, sonst Schätzung nach Wortlänge über die Sprechzeit."""
    saetze = story["saetze"]
    woerter = [{"wort": x, "satz": i} for i, s in enumerate(saetze) for x in s["text"].split()]
    w = whisper_zeiten(roh, [x["wort"] for x in woerter])
    if w:
        zeiten, quote = w
        for x, z in zip(woerter, zeiten): x["t"] = z
        return woerter, "whisper", round(quote, 2)
    grenzen = np.cumsum([0] + [e - s for s, e in stuecke]); sprech = grenzen[-1]
    laengen = [len(x["wort"]) + 1 for x in woerter]; ges = sum(laengen); kum = 0
    for x, l in zip(woerter, laengen):
        ts = sprech * kum / ges; kum += l
        k = min(len(stuecke) - 1, int(np.searchsorted(grenzen, ts, side="right")) - 1)
        x["t"] = stuecke[k][0] + (ts - grenzen[k])
    return woerter, "geschaetzt", None


def ton_bauen(audio, story, tmp, tempo=1.0):
    roh = os.path.join(tmp, "roh.wav")
    ff("-i", audio, "-ac", "1", "-ar", str(SR), *(["-af", f"atempo={tempo}"] if abs(tempo - 1) > 0.001 else []), roh)
    x = lese_wav(roh); stuecke = sprachstuecke(x)
    woerter, methode, quote = zeitplan(story, stuecke, roh)
    n_saetze = len(story["saetze"])
    satz_roh = [next(w["t"] for w in woerter if w["satz"] == i) for i in range(n_saetze)]

    def stueck_von(tr):  # Index des Sprechstücks, in dem (oder vor dem) die Zeit tr liegt
        for k, (s, e) in enumerate(stuecke):
            if tr < e: return k
        return len(stuecke) - 1
    kunst_stueck = set()
    for i, s in enumerate(story["saetze"]):
        if s.get("pause") and i + 1 < n_saetze:
            if len(stuecke) > 1: kunst_stueck.add(min(range(1, len(stuecke)), key=lambda k: abs(stuecke[k][0] - satz_roh[i + 1])))
    teile, aus_start, t = [], [], VORLAUF
    for k, (s, e) in enumerate(stuecke):
        if k: t += KUNSTPAUSE if k in kunst_stueck else LUECKE
        aus_start.append(t); teile.append((t, x[int(s * SR):int(e * SR)])); t += e - s
    ende = t + NACHLAUF
    spur = np.zeros(int(SR * ende))
    for t0, seg in teile: p = int(t0 * SR); spur[p:p + len(seg)] += seg

    def auf_aus(tr):  # Zeit in der Aufnahme -> Zeit im Reel
        k = stueck_von(tr); s = stuecke[k][0]
        return aus_start[k] + max(0.0, tr - s)
    for w in woerter: w["t"] = auf_aus(w["t"])
    satz_t = [auf_aus(s) for s in satz_roh]; satz_t[0] = min(satz_t[0], VORLAUF); satz_t.append(t)
    kunst_t = [aus_start[k] - KUNSTPAUSE for k in kunst_stueck]
    info = {"zeiten": methode, "treffer": quote}
    return spur, woerter, satz_t, kunst_t, ende, len(x) / SR, sum(e - s for s, e in stuecke), info


def schlag(t=0.6):
    k = np.arange(int(SR * t)) / SR; f = 110 * np.exp(-k * 4) + 40
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-k * 6)


def ding():
    k = np.arange(int(SR * 0.5)) / SR
    return (np.sin(2 * np.pi * 880 * k) + 0.6 * np.sin(2 * np.pi * 1320 * k)) / 1.6 * np.exp(-k * 7)


# ---------- Bild ----------
def gruppen(woerter):
    """Wortgruppen 1 bis 3 Wörter, Satzzeichen beendet eine Gruppe, nie auf Füllwort enden."""
    g, akt = [], []
    for w in woerter:
        if akt and w["satz"] != akt[0]["satz"]: g.append(akt); akt = []
        akt.append(w); roh = w["wort"]; ende = roh[-1] in ".,:;?!"
        if ende or (len(akt) >= 3 and roh.lower().strip(".,:;?!") not in FUELLWORT) or len(akt) >= 4:
            g.append(akt); akt = []
    if akt: g.append(akt)
    return [{"text": " ".join(w["wort"] for w in x), "t": x[0]["t"], "satz": x[0]["satz"], "woerter": x} for x in g]


def ausschnitte(gr, satz_t, takt=1.5):
    """Neuer Bildausschnitt auf Gruppenanfängen, frühestens 1,5 s nach dem letzten, plus jeder Satzanfang."""
    zeiten, letzte = [0.0], 0.0
    for x in gr:
        if x["t"] - letzte >= takt or any(abs(x["t"] - s) < 0.05 for s in satz_t[1:]):
            if x["t"] - letzte >= min(0.8, takt): zeiten.append(x["t"]); letzte = x["t"]
    return zeiten


def hintergrund(st, satz, cache):
    if "bg" not in cache:
        bg = np.array(farbe(st["hintergrund"]), float); ak = np.array(farbe(st["akzent"]), float)
        yy = np.linspace(0, 1, H)[:, None, None]
        verlauf = bg * (1 - 0.35 * yy) + ak * 0.10 * (1 - yy)
        cache["bg"] = Image.fromarray(np.clip(np.repeat(verlauf, W, axis=1), 0, 255).astype(np.uint8))
    bild = satz.get("bild")
    if bild and os.path.exists(bild):
        key = "bild:" + bild
        if key not in cache:
            b = Image.open(bild).convert("RGB"); f = max(W / b.width, H / b.height) * 1.15
            b = b.resize((round(b.width * f), round(b.height * f)))
            x0, y0 = (b.width - int(W * 1.15)) // 2, (b.height - int(H * 1.15)) // 2
            b = b.crop((x0, y0, x0 + int(W * 1.15), y0 + int(H * 1.15)))
            dunkel = Image.new("RGB", b.size, (0, 0, 0)); cache[key] = Image.blend(b, dunkel, 0.35)
        return cache[key], True
    return cache["bg"], False


def icon_bild(zeichen, groesse, cache):
    key = ("icon", zeichen, groesse)
    if key not in cache:
        img = Image.new("RGBA", (groesse * 2, groesse * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        for p in EMOJI:
            try:
                d.text((groesse, groesse), zeichen, font=ImageFont.truetype(p, 109), anchor="mm", embedded_color=True)
                break
            except OSError:
                continue
        bbox = img.getbbox(); img = img.crop(bbox) if bbox else img
        f = groesse / max(1, max(img.size)); cache[key] = img.resize((max(1, int(img.width * f)), max(1, int(img.height * f))))
    return cache[key]


def text_mit_rand(d, xy, text, f, fill, rand=(0, 0, 0), anchor="mm", breite=8):
    d.text(xy, text, font=f, fill=fill, anchor=anchor, stroke_width=breite, stroke_fill=rand)


GRAFIK_FARBEN = ["#F7B538", "#2DD4BF", "#E0603F", "#8B7CF6", "#38BDF8", "#F472B6"]


def rezept(d, t, g, st, fg):
    """Grafik-Stil "rezept" (aus R1): ein Glas füllt sich, jede Zutat genau dann, wenn sie gesprochen wird."""
    zt = g.get("_t", []); zut = g["zutaten"]
    einheit = {"prise": 0.5, "teil": 1.0, "teile": 1.5}
    hoehen = [z.get("hoehe") or einheit.get(z["menge"].split()[-1].lower(), 1.0) for z in zut]
    x0, x1, y0, y1 = 620, 900, 470, 1110; px = (y1 - y0 - 20) / sum(hoehen)
    if g.get("titel"):
        f = schrift(SCHRIFT_FETT, 64)
        for i, z in enumerate(umbruch(d, g["titel"], f, W - 140)):
            text_mit_rand(d, (W // 2, 350 + i * 80), z, f, fg if i == 0 else farbe(st["akzent"]), breite=4)
    d.rounded_rectangle([x0, y0, x1, y1], 46, fill=(26, 28, 34), outline=(225, 225, 225), width=7)
    y = y1 - 10
    for i, (z, h) in enumerate(zip(zut, hoehen)):
        if t < zt[i]: break
        k = min(1.0, (t - zt[i]) / 0.35); k = 1 - (1 - k) ** 3  # weich einlaufen
        hh = h * px * k; col = farbe(z.get("farbe") or GRAFIK_FARBEN[i % len(GRAFIK_FARBEN)])
        unten = i == 0
        d.rounded_rectangle([x0 + 10, y - hh, x1 - 10, y], 36 if unten else 0, fill=col)
        if unten: d.rectangle([x0 + 10, y - hh, x1 - 10, y - min(hh, 40)], fill=col)
        mitte = y - h * px / 2
        fm, fn = schrift(SCHRIFT_FETT, 44), schrift(SCHRIFT_NORMAL, 34)
        hell = tuple(int(c * k + 90 * (1 - k)) for c in fg)
        if h * px >= 100:  # dicke Schicht: Menge und Name in zwei Zeilen
            d.text((x0 - 40, mitte - 20), z["menge"], font=fm, fill=hell, anchor="rm")
            d.text((x0 - 40, mitte + 22), z["name"], font=fn, fill=hell, anchor="rm")
        else:  # dünne Schicht: eine Zeile
            fz = schrift(SCHRIFT_FETT, 38); breit = d.textlength(z["name"], font=fz)
            d.text((x0 - 40, mitte), z["name"], font=fz, fill=hell, anchor="rm")
            d.text((x0 - 52 - breit, mitte), z["menge"] + " ", font=schrift(SCHRIFT_NORMAL, 34), fill=hell, anchor="rm")
        y -= h * px
    if g.get("fertig") and zt and t >= zt[-1] + 0.6:
        text_mit_rand(d, (W // 2, y1 + 70), g["fertig"], schrift(SCHRIFT_FETT, 56), farbe(st["akzent"]), breite=4)


SCHRIFT_SCHWER = ["C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/ariblk.ttf", "/System/Library/Fonts/Supplemental/Arial Black.ttf"] + SCHRIFT_FETT
ROT = "#F06060"


def federn(k):  # 0..1 -> leichtes Überschwingen
    k = max(0.0, min(1.0, k)); return 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2 if k < 1 else 1.0


def kinetik(img, t, szene, t0, st, fg, ak):
    """Grafik-Stil "woerter" (Wörter in Bewegung, aus R1): Schlagwörter springen einzeln ins Bild,
    jedes Element genau beim gesprochenen Wort."""
    d = ImageDraw.Draw(img); farben = {"akzent": ak, "text": fg, "rot": farbe(ROT)}
    teile = []
    if szene.get("kopf"):
        teile.append(("kopf", szene["kopf"], szene.get("kopf_farbe", "text"), t0))
    for e in szene.get("elemente", []):
        teile.append((e.get("typ", "zeile"), e["text"], e.get("farbe", "text"), e["_t"]))
    groessen = {"kopf": 100, "zeile": 92, "gross": 220, "karte": 64}
    hoehe = {"kopf": 140, "zeile": 118, "gross": 250, "karte": 128}
    fk = schrift(SCHRIFT_FETT, 64)
    kbreit = max([int(d.textlength(e["text"], font=fk)) + 170 for e in szene.get("elemente", []) if e.get("typ") == "karte"] or [0])
    sichtbar = [x for x in teile if t >= x[3] - 0.02]
    gesamt = sum(hoehe[x[0]] for x in teile); y = int(H * 0.47) - gesamt // 2; nr = 0
    for typ, text, fname, te in teile:
        h = hoehe[typ]
        if t < te - 0.02: y += h; continue
        k = (t - te) / 0.32; sk = federn(k); col = farben.get(fname, fg)
        if typ == "karte":
            nr += 1; f = schrift(SCHRIFT_FETT, groessen[typ]); dx = int((1 - min(1, k)) ** 2 * -500)
            breit = kbreit; x0 = (W - breit) // 2 + dx
            d.rounded_rectangle([x0, y + 8, x0 + breit, y + h - 14], 18, fill=(34, 37, 44))
            d.rectangle([x0, y + 8, x0 + 12, y + h - 14], fill=ak)
            d.text((x0 + 50, y + h // 2 - 3), str(nr), font=f, fill=ak, anchor="lm")
            d.text((x0 + 110, y + h // 2 - 3), text, font=f, fill=fg, anchor="lm")
        else:
            g = groessen[typ]; f = schrift(SCHRIFT_SCHWER if typ == "gross" else SCHRIFT_FETT, g)
            while d.textlength(text, font=f) > W - 110 and g > 40:
                g -= 6; f = schrift(SCHRIFT_SCHWER if typ == "gross" else SCHRIFT_FETT, g)
            if typ == "kopf":  # Buchstaben fallen einzeln ein
                x = (W - d.textlength(text, font=f)) / 2
                for i, b in enumerate(text):
                    kb = (t - te - 0.018 * i) / 0.22
                    if kb > 0:
                        dy = int((1 - federn(kb)) * -70)
                        d.text((x, y + h // 2 + dy), b, font=f, fill=col, anchor="lm")
                    x += d.textlength(b, font=f)
            else:  # Zeile und Groß: springt mit Überschwingen auf
                tb = d.textbbox((0, 0), text, font=f, anchor="lt"); bw, bh = tb[2] - tb[0] + 20, tb[3] - tb[1] + 30
                ebene = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
                ImageDraw.Draw(ebene).text((10, 10), text, font=f, fill=col, anchor="lt")
                sw = max(0.05, sk); ebene = ebene.resize((max(1, int(bw * sw)), max(1, int(bh * sw))))
                img.paste(ebene, (W // 2 - ebene.width // 2, y + h // 2 - ebene.height // 2), ebene)
        y += h


def kopfzeile(img, story, st, fg, ak, cache):
    """Teil X von 3 (oder Logo) links, Absender rechts, unter den oberen 12 %."""
    d = ImageDraw.Draw(img); y_kopf = int(H * 0.125); x = 60
    if st.get("logo") and os.path.exists(st["logo"]):
        if "logo" not in cache:
            lg = Image.open(st["logo"]).convert("RGBA"); f = 96 / max(lg.size); cache["logo"] = lg.resize((int(lg.width * f), int(lg.height * f)))
        lg = cache["logo"]; img.paste(lg, (x, y_kopf - lg.height // 2), lg); x += lg.width + 24
    if story.get("teil"):
        f = schrift(SCHRIFT_FETT, 44); tb = d.textlength(story["teil"], font=f)
        d.rounded_rectangle([x, y_kopf - 34, x + tb + 48, y_kopf + 34], 34, fill=ak)
        d.text((x + 24, y_kopf), story["teil"], font=f, fill=farbe(st["hintergrund"]), anchor="lm")
    if st.get("absender"):
        text_mit_rand(d, (W - 60, y_kopf), st["absender"], schrift(SCHRIFT_NORMAL, 40), fg, anchor="rm", breite=3)


def bild(t, story, st, gr, satz_t, schnitte, cache, ab_zeit=(None, None)):
    saetze = story["saetze"]; si = max(i for i in range(len(saetze)) if satz_t[i] <= t + 1e-6) if t >= satz_t[0] else 0
    satz = saetze[si]; fg, ak = farbe(st["text"]), farbe(st["akzent"])
    grund, ist_foto = hintergrund(st, satz, cache)
    # Bildausschnitt: Zoom 1,00 bis 1,12 um wechselnde Ankerpunkte, sanfte Fahrt dazwischen
    n = max(i for i in range(len(schnitte)) if schnitte[i] <= t); rng = np.random.default_rng(n * 7 + 3)
    lt = t - schnitte[n]; z = 1.0 + 0.06 * (n % 3) + 0.012 * lt
    ax, ay = rng.uniform(0.35, 0.65), rng.uniform(0.3, 0.55)
    gw, gh = grund.size; cw, ch = int(gw / z), int(gh / z)
    x0 = int((gw - cw) * ax); y0 = int((gh - ch) * ay)
    img = grund.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H)).convert("RGB")
    d = ImageDraw.Draw(img)
    if story.get("stil") == "kapitel":
        import kapitel
        qi = max([i for i in range(si + 1) if saetze[i].get("szene")] or [si])
        t0 = -0.35 if qi == 0 else satz_t[qi]
        akt = [x for x in gr if x["t"] <= t + 0.02 and x["satz"] == si] or ([gr[0]] if si == 0 else [])
        alt = next((saetze[j]["szene"].get("pose", "ruhig") for j in range(qi - 1, -1, -1) if saetze[j].get("szene")), "ruhig")
        kapitel.zeichne(img, t, saetze[qi], qi, sum(1 for x in saetze if x.get("szene")), t0, satz_t[qi + 1], akt[-1] if akt else None, alt, ak, cache, st)
        if story.get("teil"):  # Kennzeichnung "Beispiel · Teil X von 3" auch im Kapitel-Stil
            d = ImageDraw.Draw(img); f = schrift(SCHRIFT_FETT, 32); tb = d.textlength(story["teil"], font=f)
            d.rounded_rectangle([(W - tb) / 2 - 20, 252, (W + tb) / 2 + 20, 302], 25, fill=ak)
            d.text((W / 2, 277), story["teil"], font=f, fill=(15, 20, 26), anchor="mm")
        return img
    if story.get("stil") == "figur":
        import figur
        qi = max([i for i in range(si + 1) if saetze[i].get("szene")] or [si])
        figur.zeichne(img, t, saetze[qi], -0.35 if qi == 0 else satz_t[qi], ab_zeit, ak)
        kopfzeile(img, story, dict(st, absender=""), figur.TINTE, ak, cache)
        if st.get("absender"): d.text((W - 60, int(H * 0.125)), st["absender"], font=schrift(SCHRIFT_FETT, 38), fill=figur.TINTE, anchor="rm")
        akt = [x for x in gr if x["t"] <= t] or gr[:1]
        if akt:
            f = schrift(SCHRIFT_FETT, 74); zs = umbruch(d, akt[-1]["text"], f, W - 140); y = 1660 - 45 * (len(zs) - 1)
            for z in zs: d.text((W // 2, y), z, font=f, fill=figur.TINTE, anchor="mm"); y += 90
        return img
    if story.get("stil") == "woerter" and satz.get("szene") and not (satz.get("ab") and t >= satz_t[si]):
        kreis = int(260 + 20 * np.sin(t * 1.3))
        d.ellipse([W // 2 - kreis * 2, int(H * 0.47) - kreis * 2, W // 2 + kreis * 2, int(H * 0.47) + kreis * 2], outline=(40, 44, 52), width=3)
        kinetik(img, t, satz["szene"], -0.35 if si == 0 else satz_t[si], st, fg, ak)
        kopfzeile(img, story, st, fg, ak, cache)
        return img
    g = story.get("grafik")
    if g and si >= 1 and not satz.get("ab"):
        rezept(d, t, g, st, fg)
    elif not ist_foto and satz.get("icon"):
        ic = icon_bild(satz["icon"], int(430 * (1 + 0.04 * np.sin(t * 3))), cache)
        img.paste(ic, ((W - ic.width) // 2, int(H * 0.30) - ic.height // 2), ic)
    kopfzeile(img, story, st, fg, ak, cache)
    ab = next((s["ab"] for s in saetze if s.get("ab")), None)
    ab_start = next((satz_t[i] for i, s in enumerate(saetze) if s.get("ab")), 1e9)
    if si == 0:  # Hook: Satz 1 groß, ab Bild 0
        f = schrift(SCHRIFT_FETT, 92); zeilen = umbruch(d, story.get("hook") or satz["text"], f, W - 140)
        y = int(H * 0.56) - 60 * (len(zeilen) - 1)
        for z in zeilen:
            text_mit_rand(d, (W // 2, y), z, f, fg); y += 120
        return img
    if t >= ab_start and ab:  # A/B-Karte
        f = schrift(SCHRIFT_FETT, 76); y = int(H * 0.47)
        for z in umbruch(d, ab.get("frage", "Was würdest du tun?"), f, W - 140):
            text_mit_rand(d, (W // 2, y), z, f, fg); y += 100
        fb = schrift(SCHRIFT_FETT, 54); y += 40
        for i, (buch, txt) in enumerate((("A", ab["a"]), ("B", ab["b"]))):
            sichtbar = t >= (ab_zeit[i] if ab_zeit[i] is not None else ab_start + 0.4 + 0.5 * i)
            if not sichtbar: continue
            zeilen = umbruch(d, txt, fb, W - 330); hoch = max(150, 70 * len(zeilen) + 60)
            d.rounded_rectangle([70, y, W - 70, y + hoch], 30, fill=(0, 0, 0), outline=ak, width=6)
            d.text((150, y + hoch // 2), buch, font=schrift(SCHRIFT_FETT, 96), fill=ak, anchor="mm")
            yy = y + hoch // 2 - 35 * (len(zeilen) - 1)
            for z in zeilen: d.text((240, yy), z, font=fb, fill=fg, anchor="lm"); yy += 70
            y += hoch + 30
        return img
    # Untertitel: aktuelle Wortgruppe groß, Zahlen in Akzentfarbe
    akt = [g for g in gr if g["t"] <= t]
    if akt:
        g = akt[-1]; f = schrift(SCHRIFT_FETT, 100)
        farbe_g = ak if re.search(r"\d", g["text"]) else fg
        zeilen = umbruch(d, g["text"].upper(), f, W - 120); y = int(H * (0.74 if story.get("grafik") else 0.64)) - 60 * (len(zeilen) - 1)
        for z in zeilen: text_mit_rand(d, (W // 2, y), z, f, farbe_g, breite=10); y += 125
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True); ap.add_argument("--story", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--setup", default="mein-setup.json"); ap.add_argument("--titelbild")
    ap.add_argument("--takt", type=float, default=1.5, help="Sekunden zwischen Bildwechseln, aus dem Bauplan des Vorbilds")
    ap.add_argument("--tempo", type=float, default=1.0, help="Sprechtempo-Faktor (KI-Stimmen oft 1,1 bis 1,3), eigene Stimme meist 1,0")
    a = ap.parse_args()
    story = json.load(open(a.story, encoding="utf-8-sig"))
    if not 2 <= len(story.get("saetze", [])) <= 16: sys.exit("Bitte 2 bis 16 Sätze in die Story-Datei schreiben.")
    st = dict(STANDARD)
    if os.path.exists(a.setup):
        s = json.load(open(a.setup, encoding="utf-8-sig")); st.update(s.get("farben", {})); st["absender"] = s.get("absender", ""); st["logo"] = s.get("logo", "")
    with tempfile.TemporaryDirectory() as tmp:
        spur, woerter, satz_t, kunst_t, ende, roh_s, sprech_s, info = ton_bauen(a.audio, story, tmp, a.tempo)
        gr = gruppen(woerter); schnitte = ausschnitte(gr, satz_t, a.takt)
        rng = np.random.default_rng(1); pegel = np.max(np.abs(spur)) + 1e-9
        def lege(sig, t, db):
            p = int(SR * max(0, t)); spur[p:p + len(sig)] += sig[:max(0, len(spur) - p)] * pegel * 10 ** (db / 20)
        lege(schlag(), 0.0, -10)
        for t in schnitte[1:]: lege(wusch(rng, 0.25), t - 0.08, -22)
        for t in satz_t[1:-1]: lege(klick(), t - 0.02, -20)
        for t in kunst_t: lege(schlag(), t + 0.05, -8)
        ab_i = next((i for i, s in enumerate(story["saetze"]) if s.get("ab")), None)
        ab_zeit = [None, None]
        if ab_i is not None:
            ws = [w for w in woerter if w["satz"] == ab_i]
            for j, buch in enumerate("ab"):
                ab_zeit[j] = next((w["t"] for w in ws if norm(w["wort"]) == buch), satz_t[ab_i] + 0.4 + 0.5 * j)
                lege(ding(), ab_zeit[j] - 0.05, -14 - 2 * j)
        for i, sz in enumerate(story["saetze"]):
            if not sz.get("szene"): continue
            ws = [w for w in woerter if w["satz"] == i]; ab_t = satz_t[i]
            for k, e in enumerate(sz["szene"].get("elemente", [])):
                ziel = norm(e.get("wort", "")); tz = None
                for w in ws:
                    n = norm(w["wort"])
                    if w["t"] >= ab_t - 0.01 and ziel and (n == ziel or n.startswith(ziel) or (len(ziel) >= 5 and ziel in n)):
                        tz = w["t"]; break
                e["_t"] = tz if tz is not None else ab_t + 0.35 * (k + 1); ab_t = e["_t"]
                lege(klick(), e["_t"] - 0.02, -19)
        for i, sz in enumerate(story["saetze"]):
            pw = (sz.get("szene") or {}).get("pose_wort")
            if pw:
                sz["szene"]["_pose_t"] = next((w["t"] for w in woerter if w["satz"] == i and norm(w["wort"]).startswith(norm(pw))), satz_t[i])
        g = story.get("grafik")
        if g:
            g["_t"] = []
            for z in g["zutaten"]:
                ws = [w for w in woerter if z.get("satz") is None or w["satz"] == z["satz"] - 1]
                tz = next((w["t"] for w in ws if norm(w["wort"]).startswith(norm(z["wort"]))), satz_t[min(len(satz_t) - 2, max(1, (z.get("satz") or 2) - 1))] + 0.3)
                g["_t"].append(tz); lege(klick(), tz - 0.02, -18)
        spur = np.clip(spur, -1, 1)
        mix = os.path.join(tmp, "mix.wav"); ton = os.path.join(tmp, "ton.m4a")
        w = wave.open(mix, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((spur * 32767).astype(np.int16).tobytes()); w.close()
        ff("-i", mix, "-af", "loudnorm=I=-14:TP=-1.5", "-ar", str(SR), "-c:a", "aac", "-b:a", "192k", ton)
        titel = None
        if a.titelbild:
            titel = Image.open(a.titelbild).convert("RGB"); f = max(W / titel.width, H / titel.height)
            titel = titel.resize((round(titel.width * f), round(titel.height * f)))
            x0, y0 = (titel.width - W) // 2, (titel.height - H) // 2; titel = titel.crop((x0, y0, x0 + W, y0 + H))
        os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                              "-r", str(FPS), "-i", "-", "-i", ton, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                              "-c:a", "copy", "-shortest", "-movflags", "+faststart", a.aus], stdin=subprocess.PIPE)
        cache = {}
        for fi in range(int(dauer(ton) * FPS)):
            if titel is not None and fi < 5: p.stdin.write(titel.tobytes()); continue
            p.stdin.write(bild(fi / FPS, story, st, gr, satz_t, schnitte, cache, ab_zeit).tobytes())
        p.stdin.close(); p.wait()
    print(json.dumps({"datei": a.aus, "dauer_s": round(dauer(a.aus), 1), "aufnahme_s": round(roh_s, 1), "sprechzeit_s": round(sprech_s, 1),
                      "saetze_ab_s": [round(x, 1) for x in satz_t[:-1]], "kunstpause_ab_s": [round(x, 1) for x in kunst_t],
                      "bildwechsel": len(schnitte), "wortgruppen": len(gr), "woerter_pro_s": round(len(woerter) / max(0.1, sprech_s), 2), **info}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:
        if "ffmpeg" in str(e) or "ffprobe" in str(e) or getattr(e, "winerror", 0) == 2:
            sys.exit("Eine Datei oder ffmpeg wurde nicht gefunden. Pruef die Dateinamen. Wurde ffmpeg gerade erst installiert, starte die Claude-App neu.")
        raise
