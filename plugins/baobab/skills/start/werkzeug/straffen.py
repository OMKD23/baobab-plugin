# Stimme straffen, vor dem Bauen: lange Pausen gekürzt. Das Tempo bleibt, damit die Betonung nicht leidet.
# Aufruf:  python werkzeug/straffen.py --audio eingang/name.mp3 --aus eingang/name-straff.wav [--tempo 1.1 nur auf Wunsch]
# Kurze Pausen zwischen den Sätzen bleiben, daran erkennen die Werkzeuge die Satzanfänge.
import argparse, os, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument("--audio", required=True); ap.add_argument("--aus", required=True)
ap.add_argument("--tempo", type=float, default=1.0)
a = ap.parse_args()
if not os.path.isfile(a.audio):
    sys.exit("Datei nicht gefunden: " + a.audio)
if not 0.9 <= a.tempo <= 1.3:
    sys.exit("Bitte ein Tempo zwischen 0.9 und 1.3.")
os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
filter_kette = (f"atempo={a.tempo},silenceremove=start_periods=1:start_threshold=-40dB:"
                "stop_periods=-1:stop_duration=0.3:stop_threshold=-40dB:stop_silence=0.25")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.audio, "-ac", "1", "-ar", "44100", "-af", filter_kette, a.aus], check=True)


def laenge(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                                capture_output=True, text=True).stdout)


print(f"Fertig: {a.aus} ({laenge(a.audio):.1f} s auf {laenge(a.aus):.1f} s)")
