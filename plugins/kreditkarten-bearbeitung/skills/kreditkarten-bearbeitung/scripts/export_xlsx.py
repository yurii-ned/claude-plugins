"""Create an editable posting list from extracted credit-card transactions."""

import argparse
import json
import os
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


BOOKING_HEADERS = ('Datum', 'Sollkonto', 'Buchungstext', 'MWST', 'Habenkonto', 'Betrag', 'Währung')
CHECK_HEADERS = (
    'Excel-Zeile', 'PDF-Seite', 'Karte (Endziffern)', 'Datum im Auszug', 'Valuta',
    'Originalbetrag', 'Originalwährung', 'Belasteter Betrag', 'Abrechnungswährung', 'Hinweis',
)
DATE_FORMAT = 'dd.mm.yyyy'
AMOUNT_FORMAT = '#,##0.00##;[Red]-#,##0.00##'
HEADER_FILL = PatternFill('solid', fgColor='24344A')
REVIEW_FILL = PatternFill('solid', fgColor='FFF0CE')


def append(sheet, values):
    sheet.append(values)
    cells = sheet[sheet.max_row]
    for cell, value in zip(cells, values):
        if isinstance(value, str):
            cell.data_type = 's'
        if isinstance(value, date):
            cell.number_format = DATE_FORMAT
        if isinstance(value, Decimal):
            cell.number_format = AMOUNT_FORMAT
    return cells


def header(sheet, values):
    for cell in append(sheet, values):
        cell.fill = HEADER_FILL
        cell.font = Font(color='FFFFFF', bold=True)
        cell.alignment = Alignment(vertical='center', wrap_text=True)
    sheet.row_dimensions[sheet.max_row].height = 30


def configure(sheet, widths):
    sheet.sheet_view.showGridLines = False
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def amount(value):
    if value is None:
        return None
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError('Ein Betrag ist keine endliche Dezimalzahl.')
    return result


def source_date(value):
    return date.fromisoformat(value) if value else None


def control_result(transactions, control):
    currency = control['currency']
    card = control.get('card')
    relevant = [row for row in transactions if card is None or row.get('card') == card]
    matching = [row for row in relevant if row.get('settled_currency') == currency]
    values = [amount(row.get('settled_amount')) for row in matching]
    usable = [value for value in values if value is not None]
    extracted = sum(usable, Decimal('0'))
    expected = amount(control['expected'])
    difference = extracted - expected
    if len(usable) != len(relevant) or not relevant:
        status = 'Unvollständig'
    elif difference == 0:
        status = 'Abgeglichen'
    else:
        status = 'Differenz prüfen'
    return control['label'], currency, len(usable), expected, extracted, difference, status


def create_workbook(payload, destination):
    basis = payload['amount_basis']
    if basis not in ('original', 'settled'):
        raise ValueError('amount_basis muss original oder settled sein.')
    transactions = payload['transactions']
    if not transactions:
        raise ValueError('Keine Transaktionszeilen zur Ausgabe vorhanden.')

    workbook = Workbook()
    booking = workbook.active
    booking.title = 'Buchungsliste'
    control = workbook.create_sheet('Kontrolle')
    configure(booking, (14, 13, 56, 12, 14, 15, 12))
    configure(control, (23, 17, 18, 17, 14, 17, 21, 18, 23, 84))
    header(booking, BOOKING_HEADERS)
    booking.freeze_panes = 'B2'

    header(control, ('Abrechnung und Prüfung',))
    append(control, ('Quelle', payload['source']))
    append(control, ('Datumsregel', payload['date_rule']))
    append(control, ('Betragsbasis', 'Originalbetrag und Originalwährung' if basis == 'original' else 'Belasteter Betrag und Abrechnungswährung'))
    append(control, ('Transaktionen', len(transactions)))
    append(control, ('Kontierung', 'Sollkonten und Habenkonten prüfen. MWST manuell ergänzen.'))
    for excluded in payload.get('excluded', []):
        append(control, ('Ausgeschlossen', excluded))
    for review in payload.get('review', []):
        append(control, ('Offen', review))
    append(control, (None,))
    header(control, ('Summenabgleich', 'Währung', 'Anzahl', 'Auszug', 'Extrahiert', 'Differenz', 'Status'))
    totals = payload.get('controls', [])
    for total in totals:
        result = control_result(transactions, total)
        cells = append(control, result)
        if result[-1] != 'Abgeglichen':
            cells[6].fill = REVIEW_FILL
    if not totals:
        append(control, ('Kein vergleichbares Auszugstotal erfasst.',))
    append(control, (None,))
    header(control, CHECK_HEADERS)
    check_header = control.max_row

    for row in transactions:
        original = amount(row.get('original_amount'))
        settled = amount(row.get('settled_amount'))
        currency = row.get(f'{basis}_currency')
        booking_values = (
            source_date(row.get('date')), row.get('debit'), row.get('description'), row.get('vat'),
            row.get('credit'), original if basis == 'original' else settled, currency,
        )
        cells = append(booking, booking_values)
        for index in (0, 1, 2, 4, 5, 6):
            if booking_values[index] in (None, ''):
                cells[index].fill = REVIEW_FILL
        if row.get('note'):
            cells[2].fill = REVIEW_FILL
        for index in (1, 3, 4):
            cells[index].number_format = '@'
        append(control, (
            booking.max_row, row['page'], row.get('card'), source_date(row.get('transaction_date')),
            source_date(row.get('value_date')), original, row.get('original_currency'), settled,
            row.get('settled_currency'), row.get('note'),
        ))

    booking.auto_filter.ref = f'A1:G{booking.max_row}'
    control.auto_filter.ref = f'A{check_header}:J{control.max_row}'
    save_checked(workbook, destination, len(transactions))


def save_checked(workbook, destination, count):
    destination = Path(destination)
    with tempfile.NamedTemporaryFile(suffix='.xlsx', dir=destination.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        workbook.save(temporary_path)
        saved = load_workbook(temporary_path, read_only=True)
        try:
            booking = saved['Buchungsliste']
            rows = booking.iter_rows()
            if tuple(cell.value for cell in next(rows)) != BOOKING_HEADERS:
                raise ValueError('Unerwartete Spalten in der Buchungsliste.')
            if booking.max_row != count + 1 or booking.max_column != len(BOOKING_HEADERS):
                raise ValueError('Die gespeicherte Buchungsliste hat eine falsche Grösse.')
            for row in rows:
                if any(cell.data_type == 'f' for cell in row):
                    raise ValueError('Die Buchungsliste enthält eine unerwartete Formel.')
                if row[5].value is not None and row[5].data_type != 'n':
                    raise ValueError('Die Buchungsliste enthält einen Betrag im Textformat.')
        finally:
            saved.close()
        os.replace(temporary_path, destination)
    finally:
        temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    arguments = parser.parse_args()
    payload = json.loads(arguments.source.read_text(encoding='utf-8-sig'))
    create_workbook(payload, arguments.destination)


if __name__ == '__main__':
    main()
