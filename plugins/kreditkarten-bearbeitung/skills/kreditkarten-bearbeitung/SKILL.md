---
name: kreditkarten-bearbeitung
description: Bereitet Kreditkartenauszüge und Kreditkartenabrechnungen als Excel-Buchungslisten für Schweizer Treuhandmandate auf. Erkennt Transaktionen in digitalen PDFs und Scans, schlägt Sollkonten vor und gleicht die Summen mit dem Original ab.
---

# Kreditkarten Bearbeitung

Erstelle pro Kreditkartenabrechnung eine bearbeitbare `.xlsx` zur Prüfung. Verarbeite nur die bereitgestellten Quellen. Lies [Aufbereitung und Kontrolle](references/aufbereitung.md) vollständig. Das Blatt `Buchungsliste` enthält genau `Datum`, `Sollkonto`, `Buchungstext`, `MWST`, `Habenkonto`, `Betrag`, `Währung` in dieser Reihenfolge. Das Blatt `Kontrolle` dokumentiert Abgleich und offene Punkte. Erstelle keine Sammelbuchungen und übertrage keine Daten in die Buchhaltung.

Beginne mit der Extraktion, auch wenn Angaben zum Kontenplan oder Kartenkonto fehlen. Nutze bestätigte Kontierungen und den Kontenplan des Mandanten. Lass nicht belegte Konten leer. Frag bei Bedarf gesammelt nach Kartenkonto je Karte oder Abrechnung und dem Kontenplan. Lass `MWST` für die manuelle Ergänzung leer. Erhalte vorhandene menschliche Werte bei der Weiterbearbeitung.

Verwende [export_xlsx.py](scripts/export_xlsx.py) mit Python und `openpyxl`. Erstelle dazu das in der Referenz beschriebene JSON in einem temporären Arbeitsverzeichnis. `python export_xlsx.py input.json output.xlsx` erzeugt und prüft die Datei. Wenn `openpyxl` fehlt, verwende die verfügbare Excel-Laufzeit mit denselben Spalten, Datentypen und Prüfungen. Liefere die Excel-Datei mit kurzem Hinweis auf die bearbeiteten Seiten, Abstimmung, Betragsbasis und fehlende Angaben auf Deutsch, sofern keine andere Sprache gewünscht ist.
