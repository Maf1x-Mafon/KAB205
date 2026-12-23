"""Small, bounded roster import. No macros, formulas or file extraction."""
import base64, csv, io, re, zipfile
import xml.etree.ElementTree as ET
import portal as p

def sheet(data):
    with zipfile.ZipFile(io.BytesIO(data)) as book:
        if len(book.infolist())>200 or sum(f.file_size for f in book.infolist())>12_000_000:
            raise ValueError('Уменьшите размер книги.')
        def xml(name):
            raw=book.read(name)
            if b'<!' in raw or b'\x00' in raw:raise ValueError('Сохраните таблицу без макросов и объявлений XML.')
            return ET.fromstring(raw)
        def val(node):
            return ''.join(t.text or '' for t in node.iter() if t.tag.endswith('}t'))
        strings=[val(x) for x in xml('xl/sharedStrings.xml')] if 'xl/sharedStrings.xml' in book.namelist() else []
        tab=xml('xl/workbook.xml').find('.//{*}sheet')
        rel=next(v for k,v in tab.attrib.items() if k.endswith('}id'))
        target=next(n.get('Target') for n in xml('xl/_rels/workbook.xml.rels') if n.get('Id')==rel)
        name='xl/'+target.removeprefix('/xl/')
        if not re.fullmatch(r'xl/worksheets/[\w-]+\.xml',name):raise ValueError('Нужен обычный лист Excel.')
        for row in xml(name).findall('.//{*}sheetData/{*}row'):
            cells=['']*26
            for cell in row.findall('{*}c'):
                ref=cell.get('r','')
                if not re.fullmatch(r'[A-Z]\d+',ref):continue
                if cell.find('{*}f') is not None:raise ValueError('Вставьте значения вместо формул.')
                value=cell.findtext('{*}v','')
                if cell.get('t')=='s':value=strings[int(value)]
                if cell.get('t')=='inlineStr':value=val(cell)
                cells[ord(ref[0])-65]=value
            yield cells

def parse(raw):
    try:
        data=base64.b64decode(raw,validate=True)
        if not 0<len(data)<=1_500_000:raise ValueError()
        if data.startswith(b'PK'):source=sheet(data)
        else:
            if data.startswith((b'\xff\xfe',b'\xfe\xff')):text=data.decode('utf-16')
            else:
                try:text=data.decode('utf-8-sig')
                except UnicodeDecodeError:text=data.decode('cp1251')
            if text[:4].lower()=='sep=':text=text.partition('\n')[2]
            header=text.splitlines()[0]
            source=csv.reader(io.StringIO(text),delimiter=max(';\t,',key=header.count))
        rows=[]
        for row in source:
            if any(col.strip() for col in row):rows.append([col.strip() for col in row[:26]])
            if len(rows)>1001:raise ValueError('Не более 1000 студентов за один импорт.')
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,csv.Error,zipfile.BadZipFile,RuntimeError,ET.ParseError,EOFError,OverflowError,OSError) as exc:
        raise ValueError('Не удалось прочитать файл. Используйте CSV или XLSX без формул, до 1,5 МБ и 1000 строк.') from exc
    if not rows:raise ValueError('В файле нет строк.')
    cols=[p.normalized(x).strip(' .') for x in rows[0]]
    keys=['фио','ф.и.о','фамилия и имя','фамилия имя','фамилия имя отчество','студент','ученик','фамилия имя (отчество)']
    ids=next(([cols.index(c)] for c in keys if c in cols),None)
    if ids is None and 'имя' in cols and 'фамилия' in cols:
        ids=[cols.index(k) for k in ('фамилия','имя','отчество') if k in cols]
    offset=1 if ids else 0
    if not ids:ids=[i for i,x in enumerate(rows[0]) if x]
    if not 1<=len(ids)<=3:raise ValueError('Нужна колонка «ФИО» или «Фамилия» и «Имя».')
    result={}
    for i,row in enumerate(rows[offset:],1+offset):
        name=' '.join(' '.join(row[k] for k in ids if k<len(row)).split())
        if not name or len(name)>160 or len(name.split())<2 or not all(c.isalpha() or c in " -'’." for c in name) or not name[0].isalpha():
            raise ValueError(f'Проверьте фамилию и имя в строке {i}.')
        result.setdefault(p.normalized(name),name)
    if not result:raise ValueError('Нет данных после заголовка.')
    return result,len(rows)-offset-len(result)

def add(db,group,items):
    before=db.total_changes
    db.executemany('INSERT INTO roster(group_code,name,search_name) VALUES(?,?,?) ON CONFLICT(group_code,search_name) DO NOTHING',
                   ((group,name,key) for key,name in items.items()))
    return db.total_changes-before

