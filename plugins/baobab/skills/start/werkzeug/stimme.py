# Baobab-Ersatzstimme: spricht eine Textdatei mit der Stimme, die dein Rechner schon hat (kostenlos, klingt nach Computer).
# Aufruf:  python werkzeug/stimme.py --text eingang/text.txt --aus eingang/stimme.wav
import argparse, os, platform, subprocess, sys

PS = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$de = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'de*' } | Select-Object -First 1
if (-not $de) { exit 3 }
$s.SelectVoice($de.VoiceInfo.Name)
$s.SetOutputToWaveFile($env:BAOBAB_AUS)
$s.Speak((Get-Content -Raw -Encoding UTF8 -LiteralPath $env:BAOBAB_TEXT))
$s.Dispose()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--aus", required=True)
    a = ap.parse_args()
    text, aus = os.path.abspath(a.text), os.path.abspath(a.aus)
    os.makedirs(os.path.dirname(aus), exist_ok=True)
    if platform.system() == "Windows":
        umgebung = dict(os.environ, BAOBAB_TEXT=text, BAOBAB_AUS=aus)
        code = subprocess.run(["powershell", "-NoProfile", "-Command", PS], env=umgebung).returncode
        if code == 3:
            sys.exit("Auf diesem Rechner ist keine deutsche Stimme installiert (Einstellungen, Zeit und Sprache, Sprache, Deutsch).")
    elif platform.system() == "Darwin":
        roh = aus + ".aiff"
        code = subprocess.run(["say", "-v", "Anna", "-o", roh, "-f", text]).returncode
        if code == 0:
            code = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", roh, aus]).returncode
            os.remove(roh)
    else:
        sys.exit("Die Ersatzstimme gibt es nur unter Windows und macOS.")
    if code != 0 or not os.path.exists(aus):
        sys.exit("Die Ersatzstimme hat nicht geklappt.")
    print(aus)


if __name__ == "__main__":
    main()
