"""Read raw worksheet rows without evaluating formulas or applying cell formats."""
import re
from xml.etree import ElementTree as ET


NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
MAX_SHEET_BYTES = 256 * 1024 * 1024
MAX_STRINGS_BYTES = 64 * 1024 * 1024


class WorkbookSizeError(ValueError):
    pass


def worksheets(book):
    return tuple(name for name in book.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', name))


def open_entry(book, name, limit):
    entry = book.getinfo(name)
    if entry.file_size > limit:
        raise WorkbookSizeError()
    return book.open(entry)


def text_parts(node):
    return ''.join(child.text or '' for child in node.iter(NS + 't'))


def shared_strings(book, checkpoint=lambda: None):
    try:
        stream = open_entry(book, 'xl/sharedStrings.xml', MAX_STRINGS_BYTES)
    except KeyError:
        return []
    strings = []
    with stream:
        for _, element in ET.iterparse(stream, events=('end',)):
            if element.tag == NS + 'si':
                checkpoint()
                strings.append(text_parts(element))
                element.clear()
    return strings


def cell_value(cell, shared):
    """Return the persisted text or numeric lexeme and its declared Excel type."""
    kind = cell.get('t', 'n')
    value = cell.findtext(NS + 'v', default='')
    if cell.find(NS + 'f') is not None:
        return value, 'formula'
    if kind == 's':
        index = int(value)
        if index < 0:
            raise ValueError()
        value = shared[index]
    elif kind == 'inlineStr':
        value = text_parts(cell)
    return value, kind


def worksheet_rows(book, name):
    with open_entry(book, name, MAX_SHEET_BYTES) as stream:
        container = None
        for event, element in ET.iterparse(stream, events=('start', 'end')):
            if event == 'start' and element.tag == NS + 'sheetData':
                container = element
            elif event == 'end' and element.tag == NS + 'row' and container is not None:
                yield element
                container.remove(element)


def uses_1904_calendar(book):
    with open_entry(book, 'xl/workbook.xml', 4 * 1024 * 1024) as stream:
        properties = ET.parse(stream).getroot().find(NS + 'workbookPr')
    return properties is not None and properties.get('date1904') in ('1', 'true')
