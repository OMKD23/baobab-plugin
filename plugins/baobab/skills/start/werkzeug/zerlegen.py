# Baobab-Vorbild: ein erfolgreiches Vorbild-Reel messen, damit dein eigenes Reel dieselbe FORM bekommt (nie denselben Inhalt).
# Aufruf:  python werkzeug/zerlegen.py --video vorbild/<datei>.mp4 --aus vorbild/<name>
# Ergebnis: <name>/bauplan.json und <name>/BAUPLAN.md mit Transkript je Satz (Zeit, Wörter, Anteil), Sprechtempo,
#           Pausen, Bildwechsel-Takt, Lautheit und einem Kontaktbogen (1 Bild pro Sekunde).
# Braucht: ffmpeg, faster-whisper (python -m pip install faster-whisper).
import argparse, json, os, re, statistics, subprocess, sys


def lauf(*a):
    return subprocess.run(list(a), capture_output=True, text=True, encoding="utf-8", errors="replace")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--video", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--sprache", default=None, help="z. B. de oder en, sonst automatisch")
    a = ap.parse_args(); os.makedirs(a.aus, exist_ok=True)
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("Für das Zerlegen fehlt faster-whisper. Installieren mit: python -m pip install faster-whisper")
    dauer = float(lauf("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.video).stdout)
    ton = os.path.join(a.aus, "ton.wav")
    lauf("ffmpeg", "-y", "-loglevel", "error", "-i", a.video, "-vn", "-ac", "1", "-ar", "16000", ton)

    # 1. Sprache: Wörter mit Zeiten
    m = WhisperModel(os.environ.get("BAOBAB_WHISPER", "base"), device="cpu", compute_type="int8")
    segs, info = m.transcribe(ton, language=a.sprache, word_timestamps=True)
    woerter = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)} for s in segs for w in s.words if w.word.strip()]
    if not woerter: sys.exit("Im Vorbild ist keine Sprache zu hören. Die Methode braucht ein Reel mit Sprecher.")
    saetze, akt = [], []
    for w in woerter:
        akt.append(w)
        if re.search(r"[.!?]$", w["w"]): saetze.append(akt); akt = []
    if akt: saetze.append(akt)
    sprech = woerter[-1]["e"] - woerter[0]["s"]
    tab = [{"nr": i + 1, "start": s[0]["s"], "ende": s[-1]["e"], "woerter": len(s),
            "anteil_prozent": round(100 * (s[0]["s"] - woerter[0]["s"]) / max(0.1, sprech)), "text": " ".join(x["w"] for x in s)} for i, s in enumerate(saetze)]
    luecken = [round(woerter[i + 1]["s"] - woerter[i]["e"], 2) for i in range(len(woerter) - 1)]
    pausen = [x for x in luecken if x > 0.12]

    # 2. Bild: Schnitte und harte Wechsel (Szenenwechsel-Erkennung von ffmpeg)
    r = lauf("ffmpeg", "-i", a.video, "-vf", "scale=320:-1,scdet=threshold=4", "-an", "-f", "null", "-")
    schnitte = [round(float(x), 2) for x in re.findall(r"lavfi\.scd\.time:\s*([\d.]+)", r.stderr)]
    gebuendelt = []  # Wechsel, die weniger als 0,5 s auseinander liegen, zählen als einer (Blitze, Wackler)
    for t in schnitte:
        if not gebuendelt or t - gebuendelt[-1] >= 0.5: gebuendelt.append(t)
    abstaende = [b - a_ for a_, b in zip([0.0] + gebuendelt, gebuendelt + [dauer])]

    # 3. Ton: Lautheit
    r = lauf("ffmpeg", "-i", a.video, "-af", "ebur128", "-f", "null", "-")
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)

    # 4. Kontaktbogen zum Anschauen (1 Bild pro Sekunde)
    spalten = 6; zeilen = max(1, int(dauer) // spalten + 1)
    lauf("ffmpeg", "-y", "-loglevel", "error", "-i", a.video, "-vf", f"fps=1,scale=180:-1,tile={spalten}x{zeilen}", "-frames:v", "1",
         os.path.join(a.aus, "kontaktbogen.png"))

    plan = {"video": a.video, "dauer_s": round(dauer, 1), "sprache": info.language, "sprechzeit_s": round(sprech, 1),
            "woerter": len(woerter), "woerter_pro_s": round(len(woerter) / max(0.1, sprech), 2),
            "saetze": tab, "woerter_je_satz": [s["woerter"] for s in tab],
            "hook": {"text": tab[0]["text"], "dauer_s": round(tab[0]["ende"] - tab[0]["start"], 1), "woerter": tab[0]["woerter"]},
            "pausen": {"anzahl_ueber_0_12s": len(pausen), "summe_s": round(sum(pausen), 1), "laengste_s": max(luecken) if luecken else 0},
            "bildwechsel": {"anzahl": len(gebuendelt), "roh": len(schnitte), "zeiten_s": gebuendelt,
                            "takt_median_s": round(statistics.median(abstaende), 2) if abstaende else None},
            "lautheit_lufs": float(lufs[-1]) if lufs else None}
    json.dump(plan, open(os.path.join(a.aus, "bauplan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    md = [f"# Bauplan aus Vorbild `{os.path.basename(a.video)}`", "",
          "Nur die FORM übernehmen: Aufbau, Länge, Tempo, Hook-Art. Nie Text, Geschichte, Figuren oder Bilder des Vorbilds.", "",
          "| Wert | Vorbild |", "|---|---|",
          f"| Dauer / Sprechzeit | {plan['dauer_s']} s / {plan['sprechzeit_s']} s |",
          f"| Wörter / Wörter pro Sekunde | {plan['woerter']} / {plan['woerter_pro_s']} |",
          f"| Sätze / Wörter je Satz | {len(tab)} / {', '.join(map(str, plan['woerter_je_satz']))} |",
          f"| Hook (Satz 1) | {plan['hook']['woerter']} Wörter, {plan['hook']['dauer_s']} s |",
          f"| Pausen über 0,12 s | {plan['pausen']['anzahl_ueber_0_12s']}, zusammen {plan['pausen']['summe_s']} s |",
          f"| Bildwechsel | {len(gebuendelt)}, Takt etwa alle {plan['bildwechsel']['takt_median_s']} s (Median) |",
          f"| Lautheit | {plan['lautheit_lufs']} LUFS |", "",
          "## Sätze (ordne jedem Satz einen Baustein zu)", "",
          "Bausteine: Hook, Vorgeschichte, Steigerung, Wende (Re-Hook), Erklärung, Beleg, Nutzen, Auflösung, Frage an Zuschauer, Aufforderung (CTA).", "",
          "| # | ab s | Anteil | Wörter | Satz | Baustein |", "|---|---|---|---|---|---|"]
    md += [f"| {s['nr']} | {s['start']} | {s['anteil_prozent']} % | {s['woerter']} | {s['text']} | ? |" for s in tab]
    md += ["", "Kontaktbogen: `kontaktbogen.png` (1 Bild pro Sekunde). Anschauen: Was ist im Bild, wie groß sind Untertitel, wo sitzt der Text?"]
    open(os.path.join(a.aus, "BAUPLAN.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    os.remove(ton)
    print(json.dumps({k: plan[k] for k in ("dauer_s", "woerter", "woerter_pro_s", "bildwechsel", "lautheit_lufs")} | {"saetze": len(tab), "ordner": a.aus},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
