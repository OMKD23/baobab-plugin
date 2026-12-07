# Feinschliff: Soundeffekte auf ein Reel in einem Galerie-Stil (reel.py und story.py haben sie schon)
# Aufruf:  python werkzeug/klang.py --video fertig/name.mp4 --aus fertig/name-ton.mp4
# Die Töne erzeugt der Rechner selbst: ein Schlag zu Beginn, ein Wusch nach jeder Sprechpause.
import argparse, os, re, subprocess, sys, tempfile, wave
import numpy as np
from story import SR, schlag, wusch

ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True); ap.add_argument("--aus", required=True)
a = ap.parse_args()
if not os.path.isfile(a.video):
    sys.exit("Datei nicht gefunden: " + a.video)
if os.path.abspath(a.video) == os.path.abspath(a.aus):
    sys.exit("Bitte einen neuen Namen für --aus nehmen.")

log = subprocess.run(["ffmpeg", "-hide_banner", "-i", a.video, "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"],
                     capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
enden = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]

with tempfile.TemporaryDirectory() as tmp:
    roh = os.path.join(tmp, "roh.wav"); mix = os.path.join(tmp, "mix.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.video, "-vn", "-ac", "1", "-ar", str(SR), roh], check=True)
    w = wave.open(roh, "rb"); spur = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16) / 32768.0; w.close()
    pegel = np.max(np.abs(spur)) + 1e-9
    rng = np.random.default_rng(1)

    def lege(sig, t, db):
        p = int(SR * max(0, t)); teil = sig[:max(0, len(spur) - p)]
        spur[p:p + len(teil)] += teil * pegel * 10 ** (db / 20)

    lege(schlag(), 0.0, -10)
    gesetzt = [0.0]
    for t in enden:
        if t - gesetzt[-1] >= 1.5 and t < len(spur) / SR - 0.8:
            lege(wusch(rng, 0.25), t - 0.12, -20); gesetzt.append(t)
    spur = np.clip(spur, -1, 1)
    w = wave.open(mix, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((spur * 32767).astype(np.int16).tobytes()); w.close()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.video, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5", "-ar", str(SR), "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", a.aus], check=True)
print(f"Fertig: {a.aus} ({len(gesetzt)} Töne bei " + ", ".join(f"{t:.1f}" for t in gesetzt) + " s)")
