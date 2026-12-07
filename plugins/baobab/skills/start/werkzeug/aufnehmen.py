# Baobab-Aufnahme: macht aus einer animierten Seite (Vorlage aus der Galerie) und deiner Stimme ein fertiges Reel.
# 1) Zeiten je Satz:  python werkzeug/aufnehmen.py --audio eingang/stimme.m4a --text eingang/text.txt --nur-zeiten
# 2) Video bauen:     python werkzeug/aufnehmen.py --seite fertig/name/index.html --audio eingang/stimme.m4a --aus fertig/name.mp4 [--titelbild bild.png]
# Die Seite laeuft Bild fuer Bild in Edge oder Chrome mit angehaltener Uhr, deshalb ruckelt nichts.
import argparse, io, json, os, pathlib, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel import ff, dauer, lese_wav

sys.stdout.reconfigure(encoding="utf-8")  # sonst kommen Umlaute unter Windows verstümmelt an

W, H, FPS, SR = 1080, 1920, 30, 44100
NACHLAUF = 0.8

# CSS-Animationen laufen nicht ueber die angehaltene Uhr, deshalb stellen wir sie selbst
CSS_STELLEN = """t => { for (const a of document.getAnimations()) {
  if (a.__t0 === undefined) a.__t0 = t; a.pause(); a.currentTime = Math.max(0, t - a.__t0); } }"""


def an_pausen(woerter, stuecke, n):
    """Ohne Spracherkennung: jeden Satzanfang auf eine echte Sprechpause legen und die Woerter dazwischen verteilen."""
    geschaetzt = [next(float(w["t"]) for w in woerter if w["satz"] == i) for i in range(n)]
    pausen = [(stuecke[k][0], stuecke[k][0] - stuecke[k - 1][1]) for k in range(1, len(stuecke)) if stuecke[k][0] - stuecke[k - 1][1] >= 0.2]
    if n < 2 or len(pausen) < n - 1:
        return
    # beste Folge: nah an der Schaetzung, lange Pausen bevorzugt
    wahl = {-1: (0.0, [])}
    for i in range(1, n):
        neu = {}
        for j, (t, lang) in enumerate(pausen):
            vorher = [v for k, v in wahl.items() if k < j]
            if vorher:
                kosten, weg = min(vorher, key=lambda v: v[0])
                neu[j] = (kosten + abs(t - geschaetzt[i]) - lang,weg + [t])
        wahl = neu
        if not wahl:
            return
    grenzen = [stuecke[0][0]] + min(wahl.values(), key=lambda v: v[0])[1] + [stuecke[-1][1] + 0.01]
    for i in range(n):
        teile = [(max(s, grenzen[i]), min(e, grenzen[i + 1])) for s, e in stuecke]
        teile = [(s, e) for s, e in teile if e > s]
        ws = [w for w in woerter if w["satz"] == i]
        if not teile or not ws:
            continue
        laengen = [len(w["wort"]) + 1 for w in ws]; sprech = sum(e - s for s, e in teile); davor = 0
        for w, l in zip(ws, laengen):
            rest = sprech * davor / sum(laengen); davor += l
            for s, e in teile:
                if rest <= e - s:
                    break
                rest -= e - s
            w["t"] = s + max(0, min(rest, e - s))


def zeiten(audio, textdatei):
    from story import sprachstuecke, zeitplan
    saetze = [{"text": z.strip()} for z in open(textdatei, encoding="utf-8-sig") if z.strip()]
    if not saetze:
        sys.exit("Die Textdatei ist leer. Ein Satz je Zeile.")
    with tempfile.TemporaryDirectory() as tmp:
        roh = os.path.join(tmp, "roh.wav")
        ff("-i", audio, "-ac", "1", "-ar", str(SR), roh)
        stuecke = sprachstuecke(lese_wav(roh))
        woerter, methode, _ = zeitplan({"saetze": saetze}, stuecke, roh)
        if methode != "whisper":
            an_pausen(woerter, stuecke, len(saetze))
        laenge = dauer(roh)
    liste = []
    for i, s in enumerate(saetze):
        ws = [{"wort": w["wort"], "t": round(float(w["t"]), 2)} for w in woerter if w["satz"] == i]
        liste.append({"start": ws[0]["t"], "text": s["text"], "woerter": ws})
    print(json.dumps({"dauer_s": round(laenge + NACHLAUF, 2), "zeiten": methode, "saetze": liste}, ensure_ascii=False))


def browser_starten(pw):
    args = ["--allow-file-access-from-files", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--hide-scrollbars"]
    for kanal in ("msedge", "chrome", None):
        try:
            return pw.chromium.launch(args=args, **({"channel": kanal} if kanal else {}))
        except Exception:
            continue
    sys.exit("Weder Edge noch Chrome gefunden. Einmal ausfuehren: python -m playwright install chromium")


def aufnehmen(seite, audio, aus, titelbild, setup="mein-setup.json"):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Dafuer fehlt ein Baustein. Einmal ausfuehren: python -m pip install playwright")
    from PIL import Image
    gesamt = dauer(audio) + NACHLAUF
    if gesamt > 100:
        sys.exit("Die Aufnahme ist laenger als 99 Sekunden. Bitte kuerzer einsprechen.")
    bilder = int(gesamt * FPS)
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
    titel = None
    if titelbild:
        t = Image.open(titelbild).convert("RGB")
        f = max(W / t.width, H / t.height)
        t = t.resize((round(t.width * f), round(t.height * f)))
        x, y = (t.width - W) // 2, (t.height - H) // 2
        puffer = io.BytesIO(); t.crop((x, y, x + W, y + H)).save(puffer, "JPEG", quality=94); titel = puffer.getvalue()
    import kopf
    marke = kopf.ebene(setup)
    marke_datei = os.path.splitext(os.path.abspath(aus))[0] + "-kopf.png"
    marke.save(marke_datei)
    ab_bild = ":enable='gte(n,5)'" if titel else ""
    pruef = {int(bilder * a): n for n, a in enumerate((0.06, 0.28, 0.5, 0.72, 0.94), 1)}
    stamm = os.path.splitext(aus)[0]
    standbilder, fehler = [], []
    with sync_playwright() as pw:
        b = browser_starten(pw)
        p = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        p.on("pageerror", lambda e: fehler.append(str(e)[:200]))
        p.on("console", lambda m: fehler.append(m.text[:200]) if m.type == "error" else None)
        p.clock.install(time=0)
        p.clock.pause_at(1000)
        p.goto(pathlib.Path(seite).resolve().as_uri(), wait_until="load")
        try:
            p.evaluate("document.fonts.ready.then(() => true)")
        except Exception:
            pass
        ffm = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-",
                                "-i", audio, "-i", marke_datei, "-filter_complex", f"[1:a]loudnorm=I=-14:TP=-1.5,apad[a];[0:v][2:v]overlay=0:0{ab_bild}[v]", "-map", "[v]", "-map", "[a]",
                                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
                                "-t", f"{bilder / FPS:.3f}", "-movflags", "+faststart", aus], stdin=subprocess.PIPE)
        vorher = 0
        for i in range(bilder):
            jetzt = round((i + 1) * 1000 / FPS)
            p.clock.run_for(jetzt - vorher); vorher = jetzt
            p.evaluate(CSS_STELLEN, jetzt)
            foto = p.screenshot(type="jpeg", quality=92)
            if i in pruef:
                name = f"{stamm}-pruef-{pruef[i]}.jpg"
                kopf.stempeln(Image.open(io.BytesIO(foto)).convert("RGB"), marke).save(name, quality=90); standbilder.append(foto)
            ffm.stdin.write(titel if titel and i < 5 else foto)
            if i % (FPS * 5) == 0:
                print(f"... {i // FPS} von {int(gesamt)} Sekunden", file=sys.stderr, flush=True)
        ffm.stdin.close(); ffm.wait()
        b.close()
    os.remove(marke_datei)
    if ffm.returncode != 0:
        sys.exit("Das Video konnte nicht geschrieben werden.")
    hinweise = list(dict.fromkeys(fehler))[:5]
    if len(standbilder) > 1 and all(s == standbilder[0] for s in standbilder):
        hinweise.append("Das Bild bewegt sich nicht. Die Seite muss ohne Klick sofort starten und die Zeit aus requestAnimationFrame lesen.")
    print(json.dumps({"datei": aus, "dauer_s": round(dauer(aus), 1),
                      "pruefbilder": [f"{stamm}-pruef-{n}.jpg" for n in sorted(pruef.values())],
                      "fehler_aus_der_seite": hinweise}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--text"); ap.add_argument("--nur-zeiten", action="store_true")
    ap.add_argument("--seite"); ap.add_argument("--aus"); ap.add_argument("--titelbild"); ap.add_argument("--setup", default="mein-setup.json")
    a = ap.parse_args()
    for datei in (a.audio, a.text, a.seite, a.titelbild):
        if datei and not os.path.exists(datei):
            sys.exit(f"Datei nicht gefunden: {datei}")
    if a.nur_zeiten:
        if not a.text:
            sys.exit("Bitte --text angeben (ein Satz je Zeile).")
        return zeiten(a.audio, a.text)
    if not (a.seite and a.aus):
        sys.exit("Bitte --seite und --aus angeben.")
    aufnehmen(a.seite, a.audio, a.aus, a.titelbild, a.setup)


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:
        if "ffmpeg" in str(e) or "ffprobe" in str(e) or getattr(e, "winerror", 0) == 2:
            sys.exit("ffmpeg oder ffprobe wurde nicht gefunden. Installiere ffmpeg und starte die Claude-App neu.")
        raise
