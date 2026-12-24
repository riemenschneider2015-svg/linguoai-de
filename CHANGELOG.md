# Änderungsprotokoll

## 2.6.0

- **Schnelleres Gemini & geschützte Kontingente**: Standardmodell `gemini-3.5-flash-lite` mit reduzierter Anfragepause (`1,0 s`), `22 s` Fallback-Timeout und deaktivierten versteckten SDK-Wiederholungen (`HttpRetryOptions(attempts=1)`), damit Ausweichmodelle ohne Warte-Hänger greifen.
- **Erweiterte Fallback-Kette inklusive älterer High-Limit-Modelle**: Automatischer Wechsel über `gemini-3.1-flash-lite`, `gemini-3.1-flash-lite-preview` (`v1beta`), `gemini-3-flash-preview` (`v1beta`), `gemini-3.6-flash`, `gemini-4-hydrogen`, `gemini-2.5-flash-lite` und `gemini-2.5-flash` bei Limits (`429`), Überlastung (`503`/`504`), leeren Antworten oder nicht freigeschalteten Modellen (`403`/`404`).
- **Bis zu 4× weniger API-Requests**: Gemini verarbeitet bis zu `80` Segmente / `16.000` Zeichen pro Batch und kappt mitgesendeten Mehrfach-Kontext auf `24.000` Zeichen.
- **Desktop Google-Fallback**: Neuer Schalter *„Bei Ausfall Google Translate nutzen“* (in allen 11 Offline-UI-Sprachen, dauerhaft gespeichert) übernimmt nahtlos, falls alle Gemini-Kontingente erschöpft sind.
- **Website & Profi-Setup aktualisiert**: WebP-/Font-Preload-Optimierung auf `linguoai.de` sowie **Windows Profi-Setup `2.6.0` (`LinguoAI-Setup-2.6.0.exe`)** mit sauberem Bestands-Upgrade (Update-Cache-Bereinigung, `google-genai`-Aktualisierung und erweitertem Selbsttest).

## 2.5.0

- Optionale **Fakten-Lernzusammenfassung als PDF**: Desktop-App, CLI (`--study-summary`), Google Colab und Video Studio bieten einen eigenen Haken zum Erzeugen einer kompakten Lernhilfe aus den wichtigsten Fakten, Zahlen, Definitionen und Kernregeln des Videos.
- Zwei wählbare Modi über `--study-summary-mode`: **Mit Grafiken & Animation** (`graphics`, erzeugt `<name>.summary.pdf` samt Ablaufdiagramm und Schrittkarten plus interaktive Offline-Animation `<name>.summary.html` mit Karteikarten und Quiz) sowie **Nur Text-Zusammenfassung** (`text`, reines Fakten-PDF).
- Strenger Fakten-Prompt für Gemini (`FACT_SUMMARY_SYSTEM_PROMPT` / `build_fact_summary_prompt`) mit automatischem, deterministischem Offline-Fallback ohne API-Key oder bei Verbindungsfehlern.
- Auf dem Desktop merkt sich die App den gewählten Lernhilfe-Modus und bietet direkte Ergebnis-Buttons (**Lernhilfe (PDF)** und **Grafik & Animation**).
- Neues **Windows Profi-Setup (`LinguoAI-Setup-2.5.0.exe`)**: grafischer Setup-Assistent (plus `--silent`-Modus), der Python 3.11, FFmpeg, LinguoAI samt SHA-256-Prüfung, wählbare KI-Module (Whisper, Parakeet, NLLB, NVIDIA CUDA), optionale `.env`-Schlüssel sowie Verknüpfungen und Deinstallation vollautomatisch einrichtet.

## 2.4.0

- Die Desktop-App sucht beim Start im Hintergrund nach einer neuen stabilen GitHub-Version. Unter **Start → Systemcheck** kannst du die Prüfung abschalten oder jederzeit selbst anstoßen.
- Beim Start über `start.bat` lädt **Ja** das Update und bereitet es für den nächsten Start vor. **Nein** überspringt nur die angezeigte Version.
- Die App prüft die Dateigröße, die SHA-256-Prüfsumme und die benötigten Basispakete. Die ursprüngliche Installation und die private `.env` bleiben erhalten.
- Bei anderen Startarten führt **Ja** zur passenden GitHub-Veröffentlichung. Das Update betrifft ausschließlich die Desktop-Oberfläche.

## 2.3.1

- Beim Wechsel zu einem anderen Video löst die Desktop-App die manuell gewählte SRT des vorherigen Videos. Sie sucht dann nach passenden Untertiteln für das neue Video.
- Beim erneuten Öffnen desselben Videos bleibt die SRT erhalten. Du kannst sie auch vor dem ersten Video auswählen.
- Bei einem Ordnerauftrag ist die Auswahl einer einzelnen SRT gesperrt. Die App sucht für jedes Video separat nach gleichnamigen Untertiteln, sofern die automatische Suche aktiviert ist.

## 2.3.0

- Vorhandene SRT-Untertitel liefern den Quelltext und die Zeitmarken für Übersetzung und Vertonung.
- Desktop und CLI erkennen gleichnamige SRT-Dateien. Colab unterstützt SRT-Uploads und Drive-Sidecars.
- Whisper und Parakeet sind optionale Installationspakete. Das Studio kann SRT-Aufträge an kompatible Worker vergeben.
- Gemini wechselt bei ausgeschöpftem Tageslimit von Flash zu Flash-Lite. Kurzfristige Limits verwenden die Wartezeit des Anbieters und einen gemeinsamen Anfragetakt.
- Rekursive Ordnerverarbeitung erhält die Verzeichnisstruktur, erkennt SRT-Sprachkürzel und berücksichtigt lange Windows-Pfade.
- Der Desktop merkt sich Sprachen und Dienstauswahl, unterstützt den Wechsel der Oberflächensprache und schreibt ein rotierendes lokales Protokoll.
- Die Quellcodeversion liest private Schlüssel aus der Projektumgebung oder einer lokalen `.env`.

## 2.2.2

- Google Translate ohne Schlüssel bündelt kurze Untertitel und prüft ihre Zuordnung vor der Übernahme. Bei HTTP 429 hält die App weitere Google-Anfragen an.
- Das Video Studio beendet hängende Anfragen nach einer Frist und fragt bei Verbindungsfehlern seltener nach dem Auftragsstatus.
- Der Worker wiederholt vorübergehend fehlgeschlagene Uploads kleiner Ergebnisdateien innerhalb der bestehenden Fristen.
- Colab legt Parakeet im gewählten Modellcache ab. Bei mehreren Videos zeigt der Abschlussbericht auch Warnungen einzelner Aufträge an.
- Quellcode, Website und Colab verweisen auf `riemenschneider2015-svg/linguoai-de`. Die Website lässt sich mit korrekten Sprach- und Asset-Pfaden über GitHub Pages veröffentlichen; Colab lädt das Release-ZIP direkt aus diesem Repository.
- Whisper erhält die bereits normalisierten PCM-Audiodaten direkt. Damit entfällt der fehlerhafte Aufruf von `av.open(..., metadata_errors=...)` mit neueren PyAV-Versionen.
- Fehlende Parakeet-Modellordner und ungeeignete Quellsprachen werden vor dem Kopieren der Videos geprüft. Die Meldung erklärt den Wechsel zu Whisper oder die nötige Einrichtung.
- Die Colab-Modellauswahl erklärt, welche Spracherkennung direkt startklar ist und welche einen eigenen Modellordner benötigt.
- Anleitungen erhalten eine gemeinsame Lesebreite, abgestufte Abstände für Abschnitte und Schritte sowie kompaktere Befehls- und Hilfeblöcke.

## 2.2.1

- Dynamische Gradio-Freigabe als Standard; benannte Cloudflare-Tunnel optional mit dokumentiertem Start und Deployment.
- Veröffentlichte Website, Quellcode und Download-Artefakte auf denselben Versionsstand gebracht.
- Lokale Sprachkataloge erhalten und die Kontext-, Timing- und Colab-Verbesserungen aus 2.2.0 zusammengeführt.
- Desktop- und CLI-Standard für API-Wiederholungen auf vier Versuche vereinheitlicht.
- Kontextlimits schließen den Kürzungsmarker ein; nicht zusammenführbare Cues blockieren keine weiteren Timing-Optimierungen.

## 2.2.0

- Colab-Setup und Start in einer einzigen selbstprüfenden Zelle; verhindert fehlende `linguoai`-Imports nach ausgelassenen Zellen.
- Mehrfach-Upload von Videos und sequenzielle Batch-Verarbeitung mit gemeinsamem Fortschritt.
- Optionales Fortsetzen des Batches, wenn ein einzelnes Video fehlschlägt.
- Gemini kann nach konfigurierbaren Pausen und exponentiellen Wartezeiten erneut angefragt werden.
- Bei Gemini-Ausfall kann automatisch und segmentweise auf Google Translate gewechselt werden.
- Standardmäßig vier API-Versuche, 2,5 Sekunden Mindestabstand zwischen Gemini-Anfragen und 2 Sekunden Basis-Retry-Pause.

## 2.1.0

- Gesamttranskript als Übersetzungskontext für Gemini und unterstützte DeepL-SDKs.
- Adaptive Nutzung freier Pausen vor und nach Sprachsegmenten.
- Zeitliche Neuverteilung kleiner benachbarter Segmentgruppen.
- Automatisches Zusammenfassen überlanger Nachbar-Cues vor starker Beschleunigung.
- Optionale inhaltstreue Kürzung problematischer Zieltexte mit Gemini und erneute TTS-Prüfung.
- Bevorzugtes Tempo 1,35x; Notfall-Maximum standardmäßig 2,20x.
- Neue Tests für Kontextübergabe und adaptive Zeitplanung.
