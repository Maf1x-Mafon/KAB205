"""UTF-8 CSV and text-only XLSX for the same filtered records."""
import csv, io, re, zipfile
from xml.sax.saxutils import escape
import portal as p

def excel(start,data,filename):
    stream=io.BytesIO()
    mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    def relationship(target,kind):
        return f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/{kind}" Target="{target}"/></Relationships>'
    def cell(v,col,i):
        text=escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]','',str(v or '')))
        return f'<c r="{chr(65+col)}{i}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="{mime}.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr('_rels/.rels',relationship('xl/workbook.xml','officeDocument'))
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Студенты" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels',relationship('worksheets/sheet1.xml','worksheet'))
        rows=csv.reader(io.StringIO(data),delimiter=';')
        table=''.join(f'<row r="{i}">'+''.join(cell(v,j,i) for j,v in enumerate(row))+'</row>' for i,row in enumerate(rows,1))
        z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{ns}"><cols><col min="1" max="9" width="32" customWidth="1"/></cols><sheetData>{table}</sheetData></worksheet>')
    return p.response(start,stream.getvalue(),content_type=mime,headers=[('Content-Disposition',f'attachment; filename="{filename}.xlsx"')])

