# Baobab-Reel: aus deiner Sprachaufnahme + Szenen-Datei wird ein fertiges Reel (MP4, 1080x1920, mit Ton).
# Aufruf:  python werkzeug/reel.py --audio eingang/aufnahme.m4a --szenen eingang/szenen.json --aus fertig/reel.mp4
# Was passiert:
#   1. Stimme startet nach 1 Sekunde (Platz für den Hook im ersten Bild)
#   2. Lange Pausen in der Stimme werden gekürzt (alles über 0,15 s auf 0,08 s)
#   3. Bei jedem Szenenwechsel ein leises Wusch oder Klick, im Code erzeugt (keine Fremd-Sounds)
#   4. Szenen zoomen sanft, Wörter springen einzeln ins Bild, Untertitel unten
import argparse, json, os, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 44100
VORLAUF, NACHLAUF = 1.0, 0.5
STANDARD = {"hintergrund": "#121622", "text": "#F5F2EB", "akzent": "#E88C30", "absender": ""}
SCHRIFT_FETT = ["C:/Windows/Fonts/segoeuib.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf", "DejaVuSans-Bold.ttf"]
SCHRIFT_NORMAL = ["C:/Windows/Fonts/segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf", "DejaVuSans.ttf"]


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)


def dauer(f):
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                       capture_output=True, text=True).stdout
    return float(o)


def schrift(liste, groesse):
    for p in liste:
        try:
            return ImageFont.truetype(p, groesse)
        except OSError:
            continue
    return ImageFont.load_default(groesse)


def farbe(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lese_wav(f):
    w = wave.open(f)
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def wusch(rng, t=0.35):
    n = int(SR * t); x = rng.standard_normal(n); k = np.linspace(0, 1, n)
    y = np.zeros(n); a = 0.0
    for i in range(n):
        a += (0.02 + 0.25 * k[i]) * (x[i] - a); y[i] = a
    return y * np.sin(np.pi * k) ** 2 / np.max(np.abs(y))


def klick(t=0.06):
    k = np.arange(int(SR * t)) / SR
    return np.sin(2 * np.pi * 1800 * k) * np.exp(-k * 80)


def ton_bauen(audio, szenen, tmp):
    roh, cut, mix, fertig = (os.path.join(tmp, n) for n in ("roh.wav", "cut.wav", "mix.wav", "ton.m4a"))
    ff("-i", audio, "-ac", "1", "-ar", str(SR), roh)
    ff("-i", roh, "-af", "silenceremove=start_periods=1:start_threshold=-40dB:stop_periods=-1:stop_duration=0.15:stop_threshold=-40dB:stop_silence=0.08", cut)
    v = lese_wav(cut)
    if len(v) < SR:
        sys.exit("Die Aufnahme ist kürzer als 1 Sekunde oder sehr leise. Bitte lauter und näher am Handy aufnehmen.")
    gesamt = np.zeros(int(SR * (VORLAUF + len(v) / SR + NACHLAUF)))
    a = int(SR * VORLAUF); gesamt[a:a + len(v)] += v
    # Szenenwechsel nach Anteil der gesprochenen Wörter je Szene
    woerter = [max(1, len((s.get("text") or s["titel"]).split())) for s in szenen]
    stimme = len(v) / SR; wechsel = [0.0]; summe = 0
    for n in woerter[:-1]:
        summe += n; wechsel.append(VORLAUF + stimme * summe / sum(woerter))
    rng = np.random.default_rng(1); pegel = 10 ** (-14 / 20) * np.max(np.abs(v))
    for i, t in enumerate(wechsel):
        s = wusch(rng) if i % 2 == 0 else klick(); p = int(SR * t)
        gesamt[p:p + len(s)] += s[:len(gesamt) - p] * pegel
    gesamt = np.clip(gesamt, -1, 1)
    w = wave.open(mix, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((gesamt * 32767).astype(np.int16).tobytes()); w.close()
    ff("-i", mix, "-af", "loudnorm=I=-14:TP=-1.5", "-ar", str(SR), "-c:a", "aac", "-b:a", "192k", fertig)
    return fertig, wechsel, dauer(roh), stimme


def umbruch(d, text, f, maxb):
    zeilen, z = [], ""
    for w in text.split():
        t = (z + " " + w).strip()
        if d.textlength(t, font=f) <= maxb: z = t
        else: zeilen.append(z); z = w
    zeilen.append(z); return zeilen


def bild(szenen, i, t, t0, t1, st):
    sz = szenen[i]; bg, fg, ak = farbe(st["hintergrund"]), farbe(st["text"]), farbe(st["akzent"])
    img = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(img); lt = t - t0
    r = int(220 * min(1, lt / 0.35) ** 0.5) if i else 220
    cx, cy = W // 2, int(H * 0.30)
    if r > 0: d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=ak, width=14)
    d.text((cx, cy), sz.get("zeichen", str(i + 1)), font=schrift(SCHRIFT_FETT, 180), fill=ak, anchor="mm")
    f = schrift(SCHRIFT_FETT, 104); woerter = sz["titel"].split()
    sicht = len(woerter) if i == 0 else min(len(woerter), int(lt / 0.12) + 1)
    k = 0; y = int(H * 0.50)
    for z in umbruch(d, sz["titel"], f, W - 160):
        x = (W - d.textlength(z, font=f)) / 2
        for w in z.split():
            if k < sicht: d.text((x, y), w, font=f, fill=fg)
            x += d.textlength(w + " ", font=f); k += 1
        y += 125
    if sz.get("text"):
        fu = schrift(SCHRIFT_NORMAL, 50); uz = umbruch(d, sz["text"], fu, W - 180); y = int(H * 0.80) - 70 * len(uz)
        bb = max(d.textlength(z, font=fu) for z in uz)
        d.rounded_rectangle([(W - bb) / 2 - 28, y - 16, (W + bb) / 2 + 28, y + 70 * len(uz) + 10], 22, fill=(0, 0, 0))
        for z in uz:
            d.text(((W - d.textlength(z, font=fu)) / 2, y), z, font=fu, fill=fg); y += 70
    if st.get("absender"):
        d.text((W // 2, int(H * 0.14)), st["absender"], font=schrift(SCHRIFT_NORMAL, 40), fill=(150, 150, 160), anchor="mm")
    if st.get("logo_bild"):
        logo = st["logo_bild"]; img.paste(logo, ((W - logo.width) // 2, int(H * 0.055)), logo)
    s = 1.12 - 0.12 * min(1, lt / 0.4) + 0.02 * lt / max(0.1, t1 - t0)
    nw, nh = int(W * s), int(H * s)
    return img.resize((nw, nh)).crop(((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True); ap.add_argument("--szenen", required=True)
    ap.add_argument("--aus", required=True); ap.add_argument("--setup", default="mein-setup.json")
    ap.add_argument("--titelbild", help="PNG fuer Bild 1 und Cover: die ersten 5 Bilder (0,17 s) zeigen es, Ton unveraendert")
    a = ap.parse_args()
    if not os.path.exists(a.szenen): sys.exit(f"Datei nicht gefunden: {a.szenen}")
    szenen = json.load(open(a.szenen, encoding="utf-8-sig"))
    if not 2 <= len(szenen) <= 6: sys.exit("Bitte 2 bis 6 Szenen in die Szenen-Datei schreiben.")
    st = dict(STANDARD)
    for datei in (a.audio, a.szenen, a.titelbild):
        if datei and not os.path.exists(datei): sys.exit(f"Datei nicht gefunden: {datei}")
    if os.path.exists(a.setup):
        mein = json.load(open(a.setup, encoding="utf-8-sig"))
        st.update(mein.get("farben", {})); st["absender"] = mein.get("absender", "")
        if mein.get("logo") and os.path.exists(mein["logo"]):
            logo = Image.open(mein["logo"]).convert("RGBA"); logo.thumbnail((260, 120)); st["logo_bild"] = logo
    with tempfile.TemporaryDirectory() as tmp:
        ton, wechsel, roh, stimme = ton_bauen(a.audio, szenen, tmp)
        total = dauer(ton); grenzen = wechsel + [total]
        os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                              "-r", str(FPS), "-i", "-", "-i", ton, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                              "-c:a", "copy", "-shortest", "-movflags", "+faststart", a.aus], stdin=subprocess.PIPE)
        titel = None
        if a.titelbild:
            titel = Image.open(a.titelbild).convert("RGB")
            if titel.size != (W, H):  # auf 1080x1920 fuellen, mittig zuschneiden
                f = max(W / titel.width, H / titel.height)
                titel = titel.resize((round(titel.width * f), round(titel.height * f)))
                x, y = (titel.width - W) // 2, (titel.height - H) // 2
                titel = titel.crop((x, y, x + W, y + H))
        for fi in range(int(total * FPS)):
            if titel is not None and fi < 5:
                p.stdin.write(titel.tobytes()); continue
            t = fi / FPS; i = max(j for j in range(len(szenen)) if grenzen[j] <= t)
            p.stdin.write(bild(szenen, i, t, grenzen[i], grenzen[i + 1], st).tobytes())
        p.stdin.close(); p.wait()
    print(json.dumps({"datei": a.aus, "dauer_s": round(dauer(a.aus), 1), "aufnahme_s": round(roh, 1),
                      "stimme_nach_pausenschnitt_s": round(stimme, 1), "szenenwechsel_s": [round(x, 1) for x in wechsel]},
                     ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:
        if "ffmpeg" in str(e) or "ffprobe" in str(e) or getattr(e, "winerror", 0) == 2:
            sys.exit("ffmpeg oder ffprobe wurde nicht gefunden. Installiere ffmpeg und starte die Claude-App neu.")
        raise
