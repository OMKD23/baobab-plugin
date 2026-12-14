# Baobab-Schlüssel eintragen (Windows). Claude ruft das auf, die Person tippt nichts in PowerShell.
# Öffnet ein kleines Fenster mit verdecktem Feld, die Person fügt den Schlüssel ein und klickt OK.
# Der Schlüssel erscheint nie im Chat und nie als Befehlsargument. Ausgabe nur "OK ...abcd" oder eine Meldung.
# Aufruf:  powershell -NoProfile -ExecutionPolicy Bypass -File schluessel.ps1
param([string]$Server = "https://elefanten-os.elefanten-os-mcp.workers.dev/mcp")

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Plugin = "baobab@baobab-club"

function Claude-Pfad {
    $c = Get-Command claude -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    $p = Join-Path $env:USERPROFILE ".local\bin\claude.exe"
    if (Test-Path $p) { return $p }
    return $null
}

function Bereinige([string]$roh) {
    # Erlaubt: Leerzeichen, Zeilenumbrüche, Anführungszeichen drumherum, derselbe Schlüssel mehrfach hintereinander.
    $s = $roh -replace '[\s"''`]', ''
    $m = [regex]::Match($s, '^(eos-[A-Za-z0-9_-]{32})+$')
    if (-not $m.Success) { return @{ fehler = "Das sieht nicht wie ein Baobab-Schlüssel aus. Er beginnt mit eos- und hat danach genau 32 Zeichen." } }
    $teile = @($m.Groups[1].Captures | ForEach-Object { $_.Value } | Select-Object -Unique)
    if ($teile.Count -gt 1) { return @{ fehler = "Da stehen zwei verschiedene Schlüssel. Bitte nur einen einfügen." } }
    return @{ schluessel = $teile[0] }
}

function Pruefe([string]$k) {
    $body = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"baobab-schluessel","version":"1"}}}'
    try {
        $null = Invoke-WebRequest -Uri $Server -Method Post -UseBasicParsing -TimeoutSec 20 -ContentType "application/json" `
            -Headers @{ Authorization = "Bearer $k"; Accept = "application/json, text/event-stream" } -Body $body
        return "ok"
    } catch {
        $code = $null
        if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
        if ($code -eq 401 -or $code -eq 403) { return "abgelehnt" }
        return "nicht erreichbar"
    }
}

function Frage-Fenster {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $f = New-Object Windows.Forms.Form
    $f.Text = "Baobab-Schlüssel"; $f.Width = 460; $f.Height = 190; $f.StartPosition = "CenterScreen"; $f.TopMost = $true
    $f.FormBorderStyle = "FixedDialog"; $f.MaximizeBox = $false; $f.MinimizeBox = $false
    $l = New-Object Windows.Forms.Label
    $l.Text = "Füge hier deinen Baobab-Schlüssel ein (Strg+V) und klick auf OK.`nEr beginnt mit eos-. Du findest ihn in deiner Nachricht von Marcel."
    $l.SetBounds(12, 10, 430, 40)
    $t = New-Object Windows.Forms.TextBox
    $t.UseSystemPasswordChar = $true; $t.SetBounds(12, 58, 420, 24)
    $ok = New-Object Windows.Forms.Button; $ok.Text = "OK"; $ok.SetBounds(256, 100, 85, 28); $ok.DialogResult = "OK"
    $ab = New-Object Windows.Forms.Button; $ab.Text = "Abbrechen"; $ab.SetBounds(347, 100, 85, 28); $ab.DialogResult = "Cancel"
    $f.Controls.AddRange(@($l, $t, $ok, $ab)); $f.AcceptButton = $ok; $f.CancelButton = $ab
    $f.Add_Shown({ $f.Activate(); $t.Focus() })
    if ($f.ShowDialog() -ne "OK") { return "" }
    return $t.Text
}

if ($env:BAOBAB_TEST_NUR_FUNKTIONEN -eq "1") { return }

$eingabe = Frage-Fenster
if (-not $eingabe) { "ABBRUCH Kein Schlüssel eingegeben."; exit 3 }

$b = Bereinige $eingabe
if ($b.fehler) { "FEHLER " + $b.fehler; exit 4 }
$k = $b.schluessel
$ende = $k.Substring($k.Length - 4)

$r = Pruefe $k
if ($r -eq "abgelehnt") { "FEHLER Der Server kennt diesen Schlüssel nicht (endet auf $ende). Bitte bei Marcel nachfragen."; exit 5 }

$claude = Claude-Pfad
if (-not $claude) { "FEHLER Claude Code für die Kommandozeile fehlt. Erst Schritt 3 der Einrichtung."; exit 6 }
$json = (@{ baobab_key = $k } | ConvertTo-Json -Compress)
$ErrorActionPreference = "Continue"
$aus = $json | & $claude plugin configure $Plugin --values-stdin 2>&1 | ForEach-Object { "$_" }
$code = $LASTEXITCODE
$ErrorActionPreference = "Stop"
if ($code -ne 0) { "FEHLER Speichern ging nicht: " + ((($aus | Out-String) -replace 'eos-[A-Za-z0-9_-]+', 'eos-…').Trim()); exit 7 }
if ($r -eq "ok") { "OK Schlüssel geprüft und gespeichert (endet auf $ende). Jetzt die Claude-App ganz schließen und neu öffnen." }
else { "WARNUNG Schlüssel gespeichert (endet auf $ende), aber ungeprüft: Der Server war nicht erreichbar. Nach dem Neustart zeigt Start, ob er geht." }
