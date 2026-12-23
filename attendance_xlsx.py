"""Attendance snapshot in Office Open XML, generated without third-party packages."""
from datetime import datetime
from io import BytesIO
import re
from textwrap import wrap
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile


_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
_MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
_REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
_PKG = 'http://schemas.openxmlformats.org/package/2006'
_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.'
_MONTH = 'Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь'.split()
_SHEETS = ('Посещаемость', 'Занятия')
_CODES = {
    'absent': ('Н', 'miss'), 'manual-absent': ('Н', 'manual_miss'),
    'present': ('✓', 'yes'), 'manual-present': ('✓', 'manual_yes'),
    'pending': ('·', 'pending'), 'skip': ('—', 'quiet'), 'na': ('', 'quiet'),
}

# Each style describes a font, background, alignment and whether to draw a grid.
_STYLE = {
    'default': (0, 0, 'left', False),
    'title': (1, 2, 'left', False), 'subject': (2, 3, 'left', False),
    'legend': (3, 0, 'left', False), 'header': (4, 4, 'center', True),
    'clock': (5, 5, 'center', True), 'total_label': (4, 6, 'center', True),
    'name': (0, 0, 'left', True), 'stripe': (0, 5, 'left', True),
    'value': (0, 0, 'center', True), 'number': (3, 5, 'center', True),
    'miss': (6, 7, 'center', True), 'yes': (7, 8, 'center', True),
    'manual_miss': (6, 6, 'center', True), 'manual_yes': (7, 6, 'center', True),
    'pending': (3, 0, 'center', True), 'quiet': (3, 5, 'center', True),
    'total': (4, 5, 'center', True),
}
_INDEX = {name: n for n, name in enumerate(_STYLE)}


def _styles():
    fonts = [(11, '223142'), (15, 'FFFFFF'), (11, '203042'), (10, '516070'),
             (10, '17293D'), (9, '32475C'), (11, 'AF2929'), (11, '087454')]
    colors = ['203246', 'F3B746', 'DCE7F1', 'F2F6FA', 'FFF0BF', 'FDEAE8', 'E3F7EF']
    xml = [_XML, f'<styleSheet xmlns="{_MAIN}"><fonts count="{len(fonts)}">']
    for i, (size, color) in enumerate(fonts):
        bold = '<b/>' if i not in (0, 3, 5) else ''
        xml.append(f'<font>{bold}<sz val="{size}"/><color rgb="FF{color}"/><name val="Calibri"/></font>')
    xml.append(f'</fonts><fills count="{len(colors)+2}"><fill><patternFill patternType="none"/></fill>'
               '<fill><patternFill patternType="gray125"/></fill>')
    for color in colors:
        xml.append(f'<fill><patternFill patternType="solid"><fgColor rgb="FF{color}"/>'
                   '<bgColor indexed="64"/></patternFill></fill>')
    xml.append('</fills><borders count="2"><border/><border>')
    for edge in ('left', 'right', 'top', 'bottom'):
        xml.append(f'<{edge} style="thin"><color rgb="FFD0DBE6"/></{edge}>')
    xml.append('</border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" '
               f'borderId="0"/></cellStyleXfs><cellXfs count="{len(_STYLE)}">')
    for font, fill, align, grid in _STYLE.values():
        extra = ' indent="1" wrapText="1"' if align == 'left' else ' wrapText="1"'
        xml.append(f'<xf numFmtId="0" fontId="{font}" fillId="{fill}" borderId="{int(grid)}" '
                   'xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
                   f'<alignment horizontal="{align}" vertical="center"{extra}/></xf>')
    xml.append('</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/>'
               '</cellStyles></styleSheet>')
    return ''.join(xml)


def _column(n):
    letters = ''
    while n:
        n, pos = divmod(n-1, 26)
        letters = chr(65+pos) + letters
    return letters


def _text(value):
    # Keep literal Excel escape sequences literal. Names and topics never enter formulas.
    value = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', '', str(value))
    return escape(re.sub(r'_(?=[xX][0-9A-Fa-f]{4}_)', '_x005F_', value))


def _row(n, values, height):
    cells = [f'<row r="{n}" ht="{height}" customHeight="1">']
    for col, value, style in values:
        cell = f'<c r="{_column(col)}{n}" s="{_INDEX[style]}"'
        if type(value) is int:
            cells.append(f'{cell}><v>{value}</v></c>')
        else:
            cells.append(f'{cell} t="inlineStr"><is><t xml:space="preserve">{_text(value)}</t></is></c>')
    cells.append('</row>')
    return ''.join(cells)


def _height(text, width, minimum=23):
    lines = sum(max(1, len(wrap(line, width))) for line in text.splitlines())
    return min(405, max(minimum, lines*16+8))


def _clock(t, date):
    value = datetime.fromisoformat(t)
    return value.strftime('%H:%M' if t[:10] == date else '%d.%m %H:%M')


def _register(info, merges):
    sessions = info['sessions']
    last = len(sessions)*2 + 3
    end = _column(last)
    merges.extend(('A4:A5', 'B4:B5', f'{end}4:{end}5'))
    dates = [(1, '№', 'header'), (2, 'ФИО студента', 'header')]
    times = []
    for index, pair in enumerate(sessions):
        first = 3 + index*2
        merges.append(f'{_column(first)}4:{_column(first+1)}4')
        dates.append((first, datetime.fromisoformat(pair['start']).strftime('%d.%m'), 'header'))
        times.extend([(first, pair['start'][11:16], 'clock'), (first+1, pair['mid'][11:16], 'clock')])
    dates.append((last, 'Σ Н', 'total_label'))
    yield _row(4, dates, 21)
    yield _row(5, times, 19)
    if not info['students']:
        merges.append(f'A6:{end}6')
        yield _row(6, [(1, 'В журнале пока нет студентов', 'legend')], 26)
    for n, student in enumerate(info['students'], 1):
        values = [(1, n, 'number'), (2, student['name'], 'name' if n % 2 else 'stripe')]
        total = 0
        for index, pair in enumerate(sessions):
            marks = student['marks'].get(str(pair['id']), ('na', 'na'))
            for h, code in enumerate(marks):
                mark, style = _CODES[code]
                total += int(mark == 'Н')
                values.append((3+index*2+h, mark, style))
        values.append((last, total, 'miss' if total else 'total'))
        yield _row(n+5, values, _height(student['name'], 33))


def _schedule(info, merges):
    names = ('№', 'Дата', 'Начало', '2-я половина', 'Конец пары', 'Автоучёт до', 'Состояние учёта', 'Тема занятия')
    yield _row(4, [(c, name, 'header') for c, name in enumerate(names, 1)], 28)
    if not info['sessions']:
        merges.append('A5:H5')
        yield _row(5, [(1, 'В этом месяце занятий нет', 'legend')], 26)
    for n, pair in enumerate(info['sessions'], 1):
        start = pair['start']
        date = start[:10]
        cutoff = pair.get('cutoff') or pair['end']
        if pair.get('closed'):
            cutoff = min(pair['closed'], cutoff)
        status = {'open': 'Открыт', 'planned': 'Запланирован', 'closed': 'Закрыт'}[pair['state']]
        if pair.get('closed'):
            status = 'Закрыт вручную'
        topic = pair.get('topic') or '—'
        values = [(1, n, 'number'), (2, datetime.fromisoformat(start).strftime('%d.%m.%Y'), 'value'),
                  (3, _clock(start, date), 'value'), (4, _clock(pair['mid'], date), 'value'),
                  (5, _clock(pair['end'], date), 'value'), (6, _clock(cutoff, date), 'clock'),
                  (7, status, 'value'), (8, topic, 'name' if n % 2 else 'stripe')]
        yield _row(n+4, values, _height(topic, 35, 35))


def _sheet(info, register):
    sessions = info['sessions']
    widths = ([6, 39 if sessions else 54] + [7.6, 7.6]*len(sessions) + [9]
              if register else [6, 15, 11, 15, 15, 15, 21, 42])
    size = len(widths)
    frozen = 5 if register else 4
    count = len(info['students'] if register else sessions)
    last = f'{_column(size)}{frozen+max(1,count)}'
    yield (_XML + f'<worksheet xmlns="{_MAIN}"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>'
           f'<dimension ref="A1:{last}"/><sheetViews><sheetView workbookViewId="0" showGridLines="0">'
           f'<pane xSplit="2" ySplit="{frozen}" topLeftCell="C{frozen+1}" activePane="bottomRight" state="frozen"/>'
           '<selection pane="topRight" activeCell="C1" sqref="C1"/>'
           f'<selection pane="bottomLeft" activeCell="A{frozen+1}" sqref="A{frozen+1}"/>'
           f'<selection pane="bottomRight" activeCell="C{frozen+1}" sqref="C{frozen+1}"/>'
           '</sheetView></sheetViews><sheetFormatPr defaultRowHeight="21"/><cols>')
    for n, width in enumerate(widths, 1):
        yield f'<col min="{n}" max="{n}" width="{width}" customWidth="1"/>'
    yield '</cols><sheetData>'
    width = min(size, 10)
    merges = [f'A{i}:{_column(width)}{i}' for i in range(1, 4)]
    year, m = info['month'].split('-')
    title = f"{_SHEETS[int(not register)]}   ·   {info['group']}   ·   {_MONTH[int(m)-1]} {year}"
    subject = info.get('subject') or 'Дисциплина не указана'
    legend = ('✓ был   ·   Н отсутствовал   ·   точка — ожидается   ·   прочерк — не проводилось. '
              'Жёлтая отметка внесена вручную. Итог Н по половинам пары. Время МСК.'
              if register else 'Время московское. Указаны плановые границы пары и конец автоматического учёта.')
    if register and not sessions:
        legend = 'В этом месяце занятий нет. Показан список группы.'
    if info.get('now'):
        legend += datetime.fromisoformat(info['now']).strftime(' Выгрузка %d.%m.%Y в %H:%M МСК.')
    chars = int(sum(widths[:width])*.86)
    yield _row(1, [(1, title, 'title')], _height(title, int(chars*.68), 33))
    yield _row(2, [(1, subject, 'subject')], _height(subject, chars, 26))
    yield _row(3, [(1, legend, 'legend')], _height(legend, chars, 25))
    yield from (_register(info, merges) if register else _schedule(info, merges))
    yield f'</sheetData><mergeCells count="{len(merges)}">'
    for ref in merges:
        yield f'<mergeCell ref="{ref}"/>'
    pages = max(1, (len(sessions)+5)//6) if register else 1
    yield ('</mergeCells><printOptions horizontalCentered="1"/>'
           '<pageMargins left="0.28" right="0.28" top="0.42" bottom="0.52" header="0.2" footer="0.22"/>'
           f'<pageSetup paperSize="9" orientation="landscape" fitToWidth="{pages}" fitToHeight="0"/>'
           '<headerFooter><oddFooter>&amp;L&amp;A&amp;RСтраница &amp;P из &amp;N</oddFooter></headerFooter>'
           '</worksheet>')


def _relations(items):
    return (_XML + f'<Relationships xmlns="{_PKG}/relationships">' +
            ''.join(f'<Relationship Id="rId{i}" Type="{_REL}/{kind}" Target="{path}"/>'
                    for i, (kind, path) in enumerate(items, 1)) + '</Relationships>')


def workbook(info):
    """Return one month's group journal and the associated timetable as XLSX bytes."""
    data = BytesIO()
    with ZipFile(data, 'w', compression=ZIP_DEFLATED) as archive:
        types = {'workbook.xml': 'sheet.main', 'styles.xml': 'styles',
                 'worksheets/sheet1.xml': 'worksheet', 'worksheets/sheet2.xml': 'worksheet'}
        archive.writestr('[Content_Types].xml', _XML + f'<Types xmlns="{_PKG}/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         '<Default Extension="xml" ContentType="application/xml"/>' +
                         ''.join(f'<Override PartName="/xl/{path}" ContentType="{_TYPE}{key}+xml"/>'
                                 for path, key in types.items()) + '</Types>')
        archive.writestr('_rels/.rels', _relations([('officeDocument', 'xl/workbook.xml')]))
        archive.writestr('xl/_rels/workbook.xml.rels', _relations([
            ('worksheet', 'worksheets/sheet1.xml'), ('worksheet', 'worksheets/sheet2.xml'), ('styles', 'styles.xml')]))
        sheets = ''.join(f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>' for i, name in enumerate(_SHEETS, 1))
        titles = ''.join(f'<definedName name="_xlnm.Print_Titles" localSheetId="{i}">'
                         f"'{name}'!$A:$B,'{name}'!$1:${5-i}</definedName>" for i, name in enumerate(_SHEETS))
        archive.writestr('xl/workbook.xml', _XML + f'<workbook xmlns="{_MAIN}" xmlns:r="{_REL}">'
                         f'<bookViews><workbookView/></bookViews><sheets>{sheets}</sheets>'
                         f'<definedNames>{titles}</definedNames></workbook>')
        archive.writestr('xl/styles.xml', _styles())
        for i in (1, 2):
            with archive.open(f'xl/worksheets/sheet{i}.xml', 'w') as stream:
                for block in _sheet(info, i == 1):
                    stream.write(block.encode('utf-8'))
    return data.getvalue()
