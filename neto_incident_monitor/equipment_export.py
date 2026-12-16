"""Write the selected equipment records in the SOD workbook layout."""
from datetime import date
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from neto_incident_monitor.equipment_data import (
    BASE_END, CATEGORY, DETAILED_CATEGORY, DEVICE, EXTENDED_END, LEASE_END, LEASE_START, SERIAL_FIELDS, STATUS, STORE,
    import_checkpoint,
)
from neto_incident_monitor.equipment_table import column_value
from neto_incident_monitor.xlsx_rows import NS, WorkbookSizeError


# Headers and column dimensions from the standard SOD export.
SOD_COLUMNS = (
    ('Lp.', 'row_number', '5.89453125'),
    (STORE, 'store', '13.25'),
    (DEVICE, 'device', '17.08984375'),
    ('asset_id_sl', 'asset_id_sl', '21.78515625'),
    (STATUS, 'status', '17.2421875'),
    (CATEGORY, 'category', '22.734375'),
    (DETAILED_CATEGORY, 'detailed_category', '46.23828125'),
    (SERIAL_FIELDS[0], 'sl_serial', '28.6640625'),
    (SERIAL_FIELDS[1], 'sod_serial', '28.6640625'),
    (SERIAL_FIELDS[2], 'scanned_serial', '28.6640625'),
    (LEASE_END, 'source_lease_end', '15.0859375'),
    (LEASE_START, 'lease_start', '17.28125'),
    (BASE_END, 'base_lease_end', '45.8671875'),
    (EXTENDED_END, 'extended_lease_end', '45.58203125'),
    ('pracownik_login', 'employee_login', '19.59765625'),
    ('pracownik_ldap', 'employee_ldap', '14.78125'),
    ('lokalizacja_szczegolowa', 'detailed_location', '128.05078125'),
    ('nr_zamowienia', 'order_number', '18.875'),
    ('wlasciciel_sprzetu', 'owner', '17.0234375'),
)
MAX_EXCEL_ROWS = 1_048_576
SPREADSHEET_NS = NS[1:-1]
PACKAGE_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'
DOCUMENT_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
SHEET_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml'
XML_HEADER = '<?xml version="1.0" encoding="UTF-8"?>'
WORKBOOK_PARTS = {
    '[Content_Types].xml': f'''
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="{SHEET_TYPE}.sheet.main+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="{SHEET_TYPE}.styles+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="{SHEET_TYPE}.worksheet+xml"/>
</Types>''',
    '_rels/.rels': f'''
<Relationships xmlns="{PACKAGE_NS}">
  <Relationship Id="rId1" Type="{DOCUMENT_NS}/officeDocument" Target="xl/workbook.xml"/>
</Relationships>''',
    'xl/workbook.xml': f'''
<workbook xmlns="{SPREADSHEET_NS}" xmlns:r="{DOCUMENT_NS}">
  <workbookPr date1904="false"/>
  <bookViews><workbookView activeTab="0"/></bookViews>
  <sheets><sheet name="-" sheetId="1" r:id="rId1"/></sheets>
</workbook>''',
    'xl/_rels/workbook.xml.rels': f'''
<Relationships xmlns="{PACKAGE_NS}">
  <Relationship Id="rId1" Type="{DOCUMENT_NS}/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="{DOCUMENT_NS}/styles" Target="styles.xml"/>
</Relationships>''',
    'xl/styles.xml': f'''
<styleSheet xmlns="{SPREADSHEET_NS}">
  <numFmts count="1"><numFmt numFmtId="164" formatCode="yyyy-MM-dd"/></numFmts>
  <fonts count="2">
    <font><sz val="11.0"/><color indexed="8"/><name val="Calibri"/><family val="2"/><scheme val="minor"/></font>
    <font><name val="Calibri"/><sz val="11.0"/><b val="true"/><color indexed="9"/></font>
  </fonts>
  <fills count="4">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="darkGray"/></fill>
    <fill><patternFill patternType="mediumGray"/></fill>
    <fill><patternFill patternType="mediumGray"><bgColor indexed="54"/></patternFill></fill>
  </fills>
  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="3">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="3" borderId="0" xfId="0" applyFill="true" applyFont="true"/>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="true"/>
  </cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>''',
}
EXCEL_START = date(1899, 12, 31)
EXCEL_LEAP_CUTOFF = date(1900, 3, 1)


def worksheet_row(number, values, *, header=False):
    cells = []
    for index, value in enumerate(values):
        addr = f'{chr(ord("A") + index)}{number}'
        if isinstance(value, date) and value > EXCEL_START:
            serial = (value - EXCEL_START).days + (value >= EXCEL_LEAP_CUTOFF)
            cells.append(f'<c r="{addr}" s="2" t="n"><v>{serial}</v></c>')
        elif isinstance(value, int):
            cells.append(f'<c r="{addr}" t="n"><v>{value}</v></c>')
        else:
            style = ' s="1"' if header else ''
            text = escape(str(value) if value is not None else '', {'\r': '&#13;'})
            cells.append(f'<c r="{addr}"{style} t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>')
    return f'<row r="{number}">{"".join(cells)}</row>'.encode('utf-8')


def write_sod_workbook(stream, records, stop):
    row_count = len(records)
    if row_count >= MAX_EXCEL_ROWS:
        raise WorkbookSizeError()
    import_checkpoint(stop)
    with ZipFile(stream, 'w', compression=ZIP_DEFLATED) as workbook:
        for path, content in WORKBOOK_PARTS.items():
            workbook.writestr(path, XML_HEADER + content)
        cols = ''.join(f'<col min="{i}" max="{i}" width="{width}" customWidth="true"/>'
                       for i, (_, _, width) in enumerate(SOD_COLUMNS, 1))
        with workbook.open('xl/worksheets/sheet1.xml', 'w') as sheet:
            sheet.write((f'{XML_HEADER}<worksheet xmlns="{SPREADSHEET_NS}">'
                         f'<dimension ref="A1:S{row_count + 1}"/>'
                         '<sheetViews><sheetView workbookViewId="0" tabSelected="true"/></sheetViews>'
                         f'<sheetFormatPr defaultRowHeight="15.0"/><cols>{cols}</cols><sheetData>').encode())
            sheet.write(worksheet_row(1, (header for header, _, _ in SOD_COLUMNS), header=True))
            for number, record in enumerate(records, 2):
                import_checkpoint(stop)
                sheet.write(worksheet_row(number, (column_value(record, key) for _, key, _ in SOD_COLUMNS)))
            sheet.write(b'</sheetData><pageMargins bottom="0.75" footer="0.3" header="0.3" left="0.7" '
                        b'right="0.7" top="0.75"/></worksheet>')
    return row_count


def export_equipment(path, records, stop):
    """Write beside the destination, then replace it after the workbook is complete."""
    path = Path(path)
    import_checkpoint(stop)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix='.neto-sod-', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            row_count = write_sod_workbook(stream, records, stop)
        import_checkpoint(stop)
        os.replace(temporary, path)
        return row_count
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
