#!/bin/bash
# Baobab-Schlüssel eintragen (Mac). Claude ruft das auf, die Person tippt nichts ins Terminal.
# Öffnet ein kleines Fenster mit verdecktem Feld. Der Schlüssel erscheint nie im Chat und nie als Befehlsargument.
# Aufruf:  bash schluessel.sh
SERVER="${BAOBAB_SERVER:-https://elefanten-os.elefanten-os-mcp.workers.dev/mcp}"
PLUGIN="baobab@baobab-club"

EINGABE=$(osascript -e 'text returned of (display dialog "Füge hier deinen Baobab-Schlüssel ein (Cmd+V) und klick auf OK. Er beginnt mit eos-." default answer "" with title "Baobab-Schlüssel" with hidden answer)' 2>/dev/null) \
  || { echo "ABBRUCH Kein Schlüssel eingegeben."; exit 3; }

S=$(printf '%s' "$EINGABE" | tr -d "[:space:]\"'\`")
if ! printf '%s' "$S" | grep -qE '^(eos-[A-Za-z0-9_-]{32})+$'; then
  echo "FEHLER Das sieht nicht wie ein Baobab-Schlüssel aus. Er beginnt mit eos- und hat danach genau 32 Zeichen."; exit 4
fi
TEILE=$(printf '%s' "$S" | grep -oE 'eos-[A-Za-z0-9_-]{32}' | sort -u)
if [ "$(printf '%s\n' "$TEILE" | grep -c .)" -gt 1 ]; then echo "FEHLER Da stehen zwei verschiedene Schlüssel. Bitte nur einen einfügen."; exit 4; fi
K="$TEILE"; ENDE="${K: -4}"

# Kopfzeile über stdin (printf ist eingebaut), damit der Schlüssel nicht in der Prozessliste steht.
CODE=$(printf 'Authorization: Bearer %s\n' "$K" | curl -s -o /dev/null -w '%{http_code}' -m 20 -X POST "$SERVER" -H @- \
  -H 'content-type: application/json' -H 'accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"baobab-schluessel","version":"1"}}}')
if [ "$CODE" = "401" ] || [ "$CODE" = "403" ]; then echo "FEHLER Der Server kennt diesen Schlüssel nicht (endet auf $ENDE). Bitte bei Marcel nachfragen."; exit 5; fi

CLAUDE=$(command -v claude || echo "$HOME/.local/bin/claude")
[ -x "$CLAUDE" ] || { echo "FEHLER Claude Code für die Kommandozeile fehlt. Erst Schritt 3 der Einrichtung."; exit 6; }
printf '{"baobab_key":"%s"}' "$K" | "$CLAUDE" plugin configure "$PLUGIN" --values-stdin >/dev/null 2>&1 \
  || { echo "FEHLER Speichern ging nicht."; exit 7; }
if [ "$CODE" = "200" ]; then echo "OK Schlüssel geprüft und gespeichert (endet auf $ENDE). Jetzt die Claude-App ganz beenden (Cmd+Q) und neu öffnen."
else echo "WARNUNG Schlüssel gespeichert (endet auf $ENDE), aber ungeprüft: Der Server war nicht erreichbar. Nach dem Neustart zeigt Start, ob er geht."; fi
