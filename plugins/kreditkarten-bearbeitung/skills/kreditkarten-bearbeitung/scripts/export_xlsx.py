"""Create an editable posting list from extracted credit-card transactions."""

import argparse
import json
import os
import re
from collections import defaultdict
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


BOOKING_HEADERS = ('Datum', 'Sollkonto', 'Habenkonto', 'Beschreibung', 'MWST', 'Betrag', 'Währung')
CHECK_HEADERS = (
    'Excel-Zeile', 'PDF-Seite', 'Karte (Endziffern)', 'Datum im Auszug', 'Valuta',
    'Originalbetrag', 'Originalwährung', 'Belasteter Betrag', 'Abrechnungswährung', 'Hinweis',
)
DATE_FORMAT = 'dd.mm.yyyy'
AMOUNT_FORMAT = '#,##0.00##;[Red]-#,##0.00##'
HEADER_FILL = PatternFill('solid', fgColor='24344A')
REVIEW_FILL = PatternFill('solid', fgColor='FFF0CE')
INPUT_FILL = PatternFill('solid', fgColor='EAF2FF')
MAPPING_HEADER_ROW = 6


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


def account(value):
    if value in (None, ''):
        return None
    value = str(value).strip()
    if not re.fullmatch(r'[0-9]{4}', value):
        raise ValueError('Kontonummern müssen aus vier Ziffern bestehen.')
    return value


def unique_value(values):
    return next(iter(values)) if len(values) == 1 else None


def add_account_validation(sheet, cell_range, first_cell):
    rule = DataValidation(
        type='custom',
        formula1=f'AND(LEN({first_cell})=4,IFERROR(TEXT(--{first_cell},"0000")={first_cell}&"",FALSE))',
        allow_blank=True,
        showErrorMessage=True,
        errorTitle='Ungültige Kontonummer',
        error='Bitte eine vierstellige Kontonummer eingeben.',
    )
    sheet.add_data_validation(rule)
    rule.add(cell_range)


def create_mapping(sheet, payload, transactions):
    configure(sheet, (56, 18, 17, 12, 4, 23, 20))
    sheet.column_dimensions['D'].hidden = True
    header(sheet, ('Kreditkartenkonto', 'Standardkonto'))
    default_account = account(payload.get('card_account'))
    append(sheet, ('Vierstelliges Konto des Mandanten', default_account))
    sheet['B2'].fill = INPUT_FILL
    sheet['B2'].number_format = '@'
    add_account_validation(sheet, 'B2', 'B2')
    append(sheet, ('Aufwandskonto und MWST-Code je Gruppe eintragen.',))
    append(sheet, ('Buchungsliste übernimmt die Eingaben automatisch.',))
    append(sheet, (None,))
    header(sheet, ('Zuordnung', 'Aufwandskonto', 'MWST-Code', 'ID'))

    groups = {}
    row_ids = []
    legacy_card_accounts = defaultdict(set)
    card_labels = {}
    for row in transactions:
        card = row.get('card') or ''
        card_labels.setdefault(card, None)
        legacy_card = account(row.get('credit'))
        if legacy_card is not None:
            legacy_card_accounts[card].add(legacy_card)

        label = ' '.join((row.get('mapping_key') or row.get('description') or '').split())
        # An unidentified transaction must get its own editable mapping row.
        key = label.casefold() if label else len(row_ids)
        group = groups.setdefault(key, (len(groups) + 1, label or 'Nicht zugeordnet', set(), set()))
        row_ids.append(group[0])
        proposal = account(row.get('expense_account') or row.get('debit'))
        if proposal is not None:
            group[2].add(proposal)
        if row.get('vat') not in (None, ''):
            group[3].add(str(row['vat']))

    for rule_id, label, expenses, taxes in groups.values():
        cells = append(sheet, (label, unique_value(expenses), unique_value(taxes), rule_id))
        for cell, candidates in zip(cells[1:3], (expenses, taxes)):
            cell.fill = REVIEW_FILL if len(candidates) > 1 else INPUT_FILL
            cell.number_format = '@'

    first = MAPPING_HEADER_ROW + 1
    last = sheet.max_row
    sheet.add_table(Table(displayName='Kontierungsregeln', ref=f'A{MAPPING_HEADER_ROW}:D{last}'))
    add_account_validation(sheet, f'B{first}:B{last}', f'B{first}')
    sheet.freeze_panes = f'B{first}'

    known_accounts = payload.get('card_accounts', {})
    if any(card_labels) or any(legacy_card_accounts.values()):
        sheet['F1'] = 'Karte (Endziffern)'
        sheet['G1'] = 'Abweichendes Konto'
        for cell in (sheet['F1'], sheet['G1']):
            cell.fill = HEADER_FILL
            cell.font = Font(color='FFFFFF', bold=True)
            cell.alignment = Alignment(vertical='center', wrap_text=True)
        for index, card in enumerate(card_labels, 2):
            legacy_accounts = legacy_card_accounts[card]
            candidates = account(known_accounts.get(card)) or unique_value(legacy_accounts)
            for column, value in ((6, card or 'Ohne Kartenzuordnung'), (7, candidates)):
                cell = sheet.cell(index, column, value)
                if isinstance(value, str):
                    cell.data_type = 's'
                cell.number_format = '@'
            sheet.cell(index, 7).fill = REVIEW_FILL if not candidates and len(legacy_accounts) > 1 else INPUT_FILL
            card_labels[card] = f'Mapping!$G${index}'
        add_account_validation(sheet, f'G2:G{len(card_labels) + 1}', 'G2')

    return row_ids, first, last, card_labels


def mapped_value(reference):
    return f'IF({reference}="","",{reference}&"")'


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
    mapping = workbook.create_sheet('Mapping')
    control = workbook.create_sheet('Kontrolle')
    rule_ids, first_rule, last_rule, card_references = create_mapping(mapping, payload, transactions)
    configure(booking, (14, 13, 14, 56, 12, 15, 12))
    configure(control, (23, 17, 18, 17, 14, 17, 21, 18, 23, 84))
    header(booking, BOOKING_HEADERS)
    booking.freeze_panes = 'B2'

    header(control, ('Abrechnung und Prüfung',))
    append(control, ('Quelle', payload['source']))
    append(control, ('Datumsregel', payload['date_rule']))
    append(control, ('Betragsbasis', 'Originalbetrag und Originalwährung' if basis == 'original' else 'Belasteter Betrag und Abrechnungswährung'))
    append(control, ('Transaktionen', len(transactions)))
    append(control, ('Kontierung', 'Kreditkartenkonto, Aufwandskonto und MWST-Code im Blatt Mapping erfassen oder prüfen.'))
    append(control, ('Rückerstattungen', 'Die Buchungsliste zeigt positive Beträge mit Kreditkartenkonto im Soll. Die Kontrolle enthält die Quellbeträge mit Vorzeichen.'))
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

    for row, rule_id in zip(transactions, rule_ids):
        original = amount(row.get('original_amount'))
        settled = amount(row.get('settled_amount'))
        currency = row.get(f'{basis}_currency')
        signed_amount = original if basis == 'original' else settled
        booking_values = (
            source_date(row.get('date')), None, None, row.get('description'),
            None, abs(signed_amount) if signed_amount is not None else None, currency,
        )
        cells = append(booking, booking_values)
        for index in (0, 3, 5, 6):
            if booking_values[index] in (None, ''):
                cells[index].fill = REVIEW_FILL
        if row.get('note'):
            cells[3].fill = REVIEW_FILL
        for index in (1, 2, 4):
            cells[index].number_format = '@'

        rule_match = f'MATCH({rule_id},Mapping!$D${first_rule}:$D${last_rule},0)'
        expense = f'INDEX(Mapping!$B${first_rule}:$B${last_rule},{rule_match})'
        vat = f'INDEX(Mapping!$C${first_rule}:$C${last_rule},{rule_match})'
        default_card = mapped_value('Mapping!$B$2')
        specific_card = card_references.get(row.get('card') or '')
        card = f'IF({specific_card}="",{default_card},{specific_card}&"")' if specific_card else default_card
        if signed_amount:
            expense_index, card_index = (1, 2) if signed_amount > 0 else (2, 1)
            expense_override = account(row.get('expense_override'))
            cells[expense_index].value = expense_override or f'={mapped_value(expense)}'
            cells[card_index].value = f'={card}'
        vat_override = row.get('vat_override')
        if vat_override is not None:
            cells[4].value = str(vat_override)
            cells[4].data_type = 's'
        else:
            cells[4].value = f'={mapped_value(vat)}'
        append(control, (
            booking.max_row, row['page'], row.get('card'), source_date(row.get('transaction_date')),
            source_date(row.get('value_date')), original, row.get('original_currency'), settled,
            row.get('settled_currency'), row.get('note'),
        ))

    for column in ('B', 'C'):
        booking.conditional_formatting.add(
            f'{column}2:{column}{booking.max_row}',
            FormulaRule(formula=[f'LEN({column}2)=0'], fill=REVIEW_FILL),
        )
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
            mapping = saved['Mapping']
            if mapping.cell(MAPPING_HEADER_ROW, 1).value != 'Zuordnung':
                raise ValueError('Die gespeicherte Mapping-Tabelle fehlt.')
            for row in rows:
                for index, cell in enumerate(row):
                    if cell.data_type == 'f' and (index not in (1, 2, 4) or 'Mapping!' not in cell.value):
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
