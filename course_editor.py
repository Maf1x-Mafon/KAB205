"""Edit teaching materials separately from student submissions."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

import os_plan
import portal as p


def plan(key):
    with p.database() as db:
        row = db.execute("SELECT content FROM course_plans WHERE course=?", (key,)).fetchone()
    return json.loads(row[0]) if row else os_plan.PLANS[key]


def source(key, path):
    if key=='python':
        return python_blocks(path.read_text(encoding='utf8'))
    if key in os_plan.IDS:
        fields = ('title', 'body', 'task', 'quiz')
        return json.dumps([{f: item[f] for f in fields} for item in plan(key)],
                          ensure_ascii=False, indent=2)
    return path.read_text(encoding='utf-8')


def revision(text):
    return hashlib.sha256(text.encode()).hexdigest()


def validate_plan(key, text):
    rows = json.loads(text)
    base = os_plan.PLANS[key]
    if not isinstance(rows, list) or len(rows) != len(base):
        raise ValueError
    result = []
    for data, old in zip(rows, base):
        if not isinstance(data, dict) or set(data) != {'title','task','body','quiz'}:
            raise ValueError
        if not all(isinstance(data[k], list) for k in ('body','quiz')):
            raise ValueError
        if len(data['quiz']) != len(old['quiz']) or bool(data['task']) != bool(old['task']) or bool(data['body']) != bool(old['body']):
            raise ValueError
        if not isinstance(data['task'], str) or (data['task'] and not data['task'].strip()):
            raise ValueError
        if any(not isinstance(v, str) or not v.strip() or len(v)>10000 for v in [data['title'],*data['quiz'],*data['body']]):
            raise ValueError
        if len(set(data['quiz'][1:])) != len(data['quiz'])-1:
            raise ValueError
        result.append({**old, **data})
    return json.dumps(result,ensure_ascii=False)


def replace(path, text):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, encoding='utf8',delete=False) as tmp:
        try:
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def handle(env, start, key, path, active):
    import courses, academic
    def reply(payload, status='200 OK'):
        return p.response(start,json.dumps(payload,ensure_ascii=False),status,
                          content_type='application/json',headers=[('Cache-Control','no-store')])
    if academic.role(active) not in academic.GROUP_MANAGERS:
        return reply({},'403 Forbidden')
    native = key in os_plan.IDS
    if env['REQUEST_METHOD']=='GET':
        current=source(key,path)
        return reply(dict(text=current,version=revision(current),native=native,python=key=='python'))
    if env['REQUEST_METHOD']!='POST':
        return reply({},'405 Method Not Allowed')
    changed=False
    try:
        data=courses.data(env)
        text=data['text']
        if not isinstance(text,str) or not text.strip() or len(text.encode())>26000000:
            raise ValueError
        if native:
            encoded=validate_plan(key,text)
        elif key!='python':
            count=courses.detected_lessons(text)
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE')
            current=source(key,path)
            if revision(current)!=data['version']:
                return reply(dict(error='Материал уже изменён. Скопируйте свои правки и обновите страницу.'),'409 Conflict')
            if key=='python':
                text=python_blocks(path.read_text(encoding='utf8'),json.loads(text))
            elif not native:
                size=db.execute('SELECT lessons FROM extra_courses WHERE id=?',(key,)).fetchone()[0]
                if count!=size and (key==academic.LINUX or db.execute('SELECT 1 FROM extra_work WHERE course=? LIMIT 1',(key,)).fetchone()):
                    return reply(dict(error='Нельзя менять число уроков в системном модуле или при наличии работ. Создайте новый модуль.'),'409 Conflict')
                db.execute('UPDATE extra_courses SET lessons=? WHERE id=?',(count,key))
            db.execute('INSERT INTO course_revisions(course,editor,content) VALUES(?,?,?)',(key,active['login'],current))
            db.execute('DELETE FROM course_revisions WHERE course=? AND id NOT IN (SELECT id FROM course_revisions WHERE course=? ORDER BY id DESC LIMIT 3)',(key,key))
            if native:
                db.execute('INSERT OR REPLACE INTO course_plans VALUES(?,?)',(key,encoded))
            else:
                replace(path,text)
                changed=True
        return reply(dict(saved=True))
    except (ValueError,KeyError,TypeError,RecursionError):
        return reply(dict(error='Проверьте формат, обязательные поля и размер материала.'),'400 Bad Request')
    except Exception:
        if changed:
            replace(path,current)
        raise


def python_blocks(document, edits=None):
    """Expose only text nodes in lesson markup. Keep all scripts and tags immutable."""
    from html.parser import HTMLParser
    from html import escape
    offsets = [0]
    import re
    offsets.extend(m.end() for m in re.finditer('\n',document))
    blocks, spans = [], []

    class Reader(HTMLParser):
        depth = 0
        def handle_starttag(self, tag, attrs):
            if tag == 'section':
                if dict(attrs).get('class') == 'lesson-page':
                    self.depth = 1
                    blocks.append([])
                elif self.depth:
                    self.depth += 1

        def handle_endtag(self, tag):
            if tag == 'section' and self.depth:
                self.depth -= 1

        def handle_data(self, value):
            if not self.depth or not value.strip() or self.lasttag not in {'p','li','strong','em','h1','h2','h3','h4','span','code','pre','td','th','b','i'}:
                return
            line, col = self.getpos()
            start = offsets[line-1]+col
            blocks[-1].append(value)
            spans.append((start,start+len(value)))
    parser=Reader(convert_charrefs=False)
    parser.feed(document)
    parser.close()
    if edits is None:
        return json.dumps(blocks,ensure_ascii=False,indent=2)
    if not isinstance(edits,list) or len(edits)!=len(blocks):
        raise ValueError
    result=[]
    cursor=0
    spans=iter(spans)
    for before,after in zip(blocks,edits):
        if not isinstance(after,list) or len(after)!=len(before):
            raise ValueError
        for old,new in zip(before,after):
            start,end=next(spans)
            if not isinstance(new,str) or not new.strip():
                raise ValueError
            if old!=new:
                result.extend((document[cursor:start],escape(new,quote=False)))
                cursor=end
    return ''.join(result)+document[cursor:]
