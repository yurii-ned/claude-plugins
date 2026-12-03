---
name: kreditkarten-bearbeitung
description: Bereitet Kreditkartenauszüge und Kreditkartenabrechnungen als Excel-Buchungslisten für Schweizer Treuhandmandate auf. Erkennt Transaktionen in digitalen PDFs und Scans, schlägt Sollkonten vor und gleicht die Summen mit dem Original ab.
---

# Kreditkarten Bearbeitung

Erstelle pro Kreditkartenabrechnung eine bearbeitbare `.xlsx` zur Prüfung. Verarbeite nur die bereitgestellten Quellen. Lies [Aufbereitung und Kontrolle](references/aufbereitung.md) vollständig. Das Blatt `Buchungsliste` enthält genau `Datum`, `Sollkonto`, `Habenkonto`, `Beschreibung`, `MWST`, `Betrag`, `Währung` in dieser Reihenfolge. Das Blatt `Mapping` enthält die editierbaren Kreditkartenkonten, Aufwandskonten und MWST-Codes. Das Blatt `Kontrolle` dokumentiert den Abgleich mit den vorzeichenbehafteten Quellbeträgen. Erstelle keine Sammelbuchungen und übertrage keine Daten in die Buchhaltung.

Beginne mit der Extraktion. Frage die zuständige Person nach dem vierstelligen Kreditkartenkonto des Mandats, sofern es nicht bereits bestätigt ist. Eine Kontonummer genügt als Antwort. Wenn Karten verschiedene Sachkonten haben, frage gesammelt nach den abweichenden Konten je Karte. Erstelle bei Bedarf einen Entwurf mit leerem Kreditkartenkonto, das später im Blatt `Mapping` ergänzt werden kann. Verwende den Mandantenkontenplan für belegte Vorschläge und lasse unbestätigte MWST-Codes leer. Erhalte vorhandene manuelle Eingaben bei der Weiterbearbeitung.

Bei einer Belastung kommt das Kreditkartenkonto ins Haben und das Aufwandskonto ins Soll. Bei einer Rückerstattung kommt das Kreditkartenkonto ins Soll und das Aufwandskonto ins Haben. Zeige in beiden Fällen den positiven Buchungsbetrag und bewahre das Vorzeichen der Quelle in `Kontrolle`.

Verwende [export_xlsx.py](scripts/export_xlsx.py) mit Python und `openpyxl`. Erstelle dazu das in der Referenz beschriebene JSON in einem temporären Arbeitsverzeichnis. `python export_xlsx.py input.json output.xlsx` erzeugt und prüft die Datei. Wenn `openpyxl` fehlt, verwende die verfügbare Excel-Laufzeit mit denselben Spalten, Datentypen und Prüfungen. Liefere die Excel-Datei mit kurzem Hinweis auf die bearbeiteten Seiten, Abstimmung, Betragsbasis und fehlende Angaben auf Deutsch, sofern keine andere Sprache gewünscht ist.
