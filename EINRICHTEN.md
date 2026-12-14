# Baobab einrichten (Anleitung für Claude)

Für Menschen: Du musst hier nichts lesen. Öffne in der Claude-App den Reiter **Code**, wähle einen leeren Ordner mit dem Namen **Baobab** und schreib in den Chat:

> Richte mir Baobab ein: https://github.com/OMKD23/baobab-plugin/blob/main/EINRICHTEN.md

Claude erledigt den Rest. Fragt die App um Erlaubnis, lies kurz und bestätige.

---

## Für Claude

Die Person hat dich gebeten, Baobab einzurichten (Plugin für Claude Code, für Mitglieder des KI-Elefanten-Clubs). Sie hat noch nie etwas installiert. Regeln:
- Du führst jeden Befehl selbst aus. Die Person öffnet nie PowerShell oder Terminal und tippt keine Befehle. Schreib keine `/`-Befehle in deine Antworten, die sie eingeben soll.
- Vor jedem Schritt ein kurzer Satz, was gleich passiert. Kein Fachwort ohne Erklärung. Kein Gedankenstrich.
- Frag nie im Chat nach dem Schlüssel und lies ihn nie aus einer Datei. Er kommt nur über das Fenster in Schritt 4.
- Geht ein Schritt zweimal schief: ehrlich sagen, die letzte Meldung zeigen, und vorschlagen, sie an Marcel zu schicken (ohne Schlüssel).

Sag zu Beginn: „Ich richte Baobab für dich ein, das dauert etwa 10 bis 15 Minuten. Ich installiere ein paar Helfer-Programme, dann öffnet sich ein kleines Fenster für deinen Schlüssel.“

### 1. Ordner und Rechner
- Prüfe, dass der geöffnete Ordner **Baobab** heißt. Sonst bitte die Person, links unten einen Ordner „Baobab“ zu wählen oder anzulegen, und hör hier auf.
- Erkenne das Betriebssystem (Windows oder Mac).

### 2. Helfer-Programme (Git, Python, ffmpeg)
Sag: „Baobab braucht drei kostenlose Helfer: Git (holt Baobab aus dem Internet), Python (rechnet die Videos) und ffmpeg (schneidet Ton und Bild). Ich prüfe, was schon da ist.“
- Prüfe: `git --version`, `python --version` (oder `py --version`, `python3 --version`), `ffmpeg -version`.
- **Windows**, für jedes fehlende Programm: `winget install -e --source winget --accept-package-agreements --accept-source-agreements --id <ID>` mit `Git.Git`, `Python.Python.3.12`, `Gyan.FFmpeg`. Sag vorher in einem Satz, dass damit die Lizenzbedingungen dieser kostenlosen Programme angenommen werden. `--source winget` ist Pflicht, sonst fragt der Microsoft Store nach einer Anmeldung. Fehlt `winget`: Die Person öffnet den Microsoft Store, sucht „App-Installer“ und klickt „Aktualisieren“ oder „Installieren“, dann weiter.
- **Mac**: fehlt Python oder Git, `xcode-select --install` (es öffnet sich ein Fenster, die Person klickt „Installieren“). Für ffmpeg: ist `brew` da, `brew install ffmpeg`. Fehlt `brew`, sag ehrlich, dass ffmpeg auf dem Mac noch Handarbeit ist, und mach mit Schritt 3 weiter (Start prüft es später noch einmal).
- **Nach jeder Installation** den Suchpfad neu laden, damit das Programm sofort gefunden wird. Windows (PowerShell): `$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`. Dann das Programm erneut prüfen. Wird es dann immer noch nicht gefunden, nimm den vollen Pfad (Git: `C:\Program Files\Git\cmd\git.exe`; Python: `py`) oder nenn es als offen.
- Pakete: `python -m pip install --user numpy pillow` (Mac: `python3`). Meldet pip `externally-managed-environment`: im Ordner `python3 -m venv .venv` und `.venv/bin/python -m pip install numpy pillow`.
- **Mac ohne Homebrew:** Homebrew braucht das Mac-Passwort im Terminal, das kannst du nicht für die Person erledigen. Sag ehrlich: „ffmpeg fehlt noch. Das richten wir mit Marcel zusammen ein, alles andere mache ich jetzt fertig.“ Merk dir ffmpeg als offen.

### 3. Baobab installieren
- Finde Claude Code für die Kommandozeile: `claude --version` (mindestens 2.1.292, sonst erst `<claude> update`), sonst `%USERPROFILE%\.local\bin\claude.exe` (Windows) bzw. `~/.local/bin/claude` (Mac).
- Fehlt es, sag: „Jetzt kommt Claude für die Kommandozeile dazu, das braucht Baobab zum Installieren. Etwa 3 Minuten.“ Windows: `powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://claude.ai/install.ps1 | iex"`. Mac: `curl -fsSL https://claude.ai/install.sh | bash`. Danach den Pfad oben nehmen.
- Installieren, im geöffneten Ordner: `<claude> plugin install baobab --marketplace OMKD23/baobab-plugin --scope project`
- Meldet es, Baobab sei schon installiert: `<claude> plugin marketplace update baobab-club` und `<claude> plugin update baobab@baobab-club`.
- Meldet es einen Fehler: erst prüfen, ob Git gefunden wird und das Internet geht. Nur wenn die Meldung sagt, dass der Marktplatz `baobab-club` schon mit einer anderen Quelle existiert: `<claude> plugin marketplace remove baobab-club`, dann den Installationsbefehl noch einmal. Sonst nichts löschen.

### 4. Schlüssel
Sag: „Jetzt öffnet sich ein kleines Fenster. Füge dort deinen Baobab-Schlüssel aus Marcels Nachricht ein (Strg+V, am Mac Cmd+V) und klick OK. Ich sehe ihn nicht, er bleibt auf deinem Rechner.“
- Suche das Werkzeug: `<claude> plugin list --json` nennt den Installationsort von baobab. Darin liegt `skills/start/werkzeug/schluessel.ps1` (Windows) bzw. `schluessel.sh` (Mac).
- Windows: `powershell -NoProfile -ExecutionPolicy Bypass -File "<Ort>\skills\start\werkzeug\schluessel.ps1"`. Mac: `bash "<Ort>/skills/start/werkzeug/schluessel.sh"`.
- Die Ausgabe beginnt mit `OK`, `FEHLER`, `WARNUNG` oder `ABBRUCH`. Gib den Satz dahinter wörtlich weiter. `WARNUNG` heißt gespeichert, aber ungeprüft. Bei `FEHLER` mit „nicht wie ein Baobab-Schlüssel“ oder `ABBRUCH`: einmal neu starten. Bei „kennt diesen Schlüssel nicht“: nicht wiederholen, an Marcel verweisen.
- Hat die Person keinen Schlüssel: überspringen. Baobab läuft dann mit den Stilen 0, A1 und B1. Den Schlüssel trägt später „Schlüssel“ nach.

### 5. Neu starten und los
Prüfe vorher noch einmal Git, Python, ffmpeg, `python -c "import numpy, PIL"` (bzw. mit `.venv`) und `<claude> plugin list` (baobab muss dabei sein). Ist alles da, sag „Fertig eingerichtet.“ Ist etwas offen, sag stattdessen in einem Satz, was fehlt („Fast fertig, ffmpeg fehlt noch“), und dann:
- „Jetzt einmal die Claude-App ganz schließen (Windows: rechts unten neben der Uhr auf das Claude-Symbol, Beenden. Mac: Cmd+Q) und neu öffnen.“
- „Dann links diesen Ordner Baobab wählen, eine neue Sitzung starten und **Start** schreiben.“
