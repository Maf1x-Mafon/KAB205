"""Общая ёлка портала. Публичный список не содержит имён или идентификаторов учётных записей."""
import json
import re
import secrets
import time
import unicodedata
from urllib.parse import parse_qs

import portal as p

BANK={'home':142,'yard':109,'childhood':116,'comic':112,'fairy_tale':114,'geek':104,'party':103}
TONES=('gold','ice','rose','mint','lilac')
WISHES=('С Новым годом!','Пусть исполняются мечты!','Лёгкой сессии и классных каникул!',
        'Пусть всё получится!','Больше радостных встреч!','Удачи в новом году!',
        'Пусть код работает с первого раза!','Тепла и уюта в каждом доме!')

def setup():
    with p.database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS winter_tree_2027(
          account INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
          public_id TEXT NOT NULL UNIQUE, toy TEXT NOT NULL, tone TEXT NOT NULL,
          caption TEXT NOT NULL, wish INTEGER NOT NULL, version TEXT NOT NULL,
          updated INTEGER NOT NULL)""")

def public_item(row):
    return dict(id=row['public_id'],toy=row['toy'],tone=row['tone'])

def detail(row):
    return dict(public_item(row),caption=row['caption'],wish=row['wish'],version=row['version'])

def validate(data):
    toy=data.get('toy')
    if not isinstance(toy,str) or not re.fullmatch(r'[a-z_]+-(0|[1-9][0-9]{0,2})',toy):
        raise ValueError()
    key,num=toy.split('-')
    if key not in BANK or int(num)>=BANK[key] or data.get('tone') not in TONES:
        raise ValueError()
    if type(data.get('wish')) is not int or not 0<=data['wish']<len(WISHES):
        raise ValueError()
    raw=data.get('caption','')
    if not isinstance(raw,str):raise ValueError()
    caption=' '.join(unicodedata.normalize('NFC',raw).split())
    if caption and (len(caption)>56 or not re.fullmatch(r"[А-Яа-яЁёA-Za-z]+(?:[ ’'-][А-Яа-яЁёA-Za-z]+)*",caption)):
        raise ValueError()
    if caption and data.get('publicSignature') is not True:
        raise ValueError()
    return toy,data['tone'],caption,data['wish']

def route(env,start):
    import appearance,community
    reply=lambda obj,status='200 OK':community.reply(start,obj,status)
    role=community.identity(env)
    student=int(role[1]) if role and role[0]=='student' else None
    moderator=bool(appearance.permitted(role))
    cfg=appearance.settings()
    active=appearance.active(cfg) and (not student or cfg['students'])
    method=env.get('REQUEST_METHOD')
    if method not in ('GET','POST'):return reply({},'405 Method Not Allowed')
    if method=='GET':
        if not active and not moderator:return reply({'closed':True},'404 Not Found')
        params=parse_qs(env.get('QUERY_STRING',''))
        with p.database() as db:
            if 'toy' in params:
                key=params['toy'][0]
                if not re.fullmatch(r'[0-9a-f]{24}',key):return reply({},'400 Bad Request')
                row=db.execute('SELECT * FROM winter_tree_2027 WHERE public_id=?',(key,)).fetchone()
                if not row:return reply({},'404 Not Found')
                return reply(detail(row))
            items=[public_item(row) for row in db.execute('SELECT public_id,toy,tone FROM winter_tree_2027 ORDER BY updated DESC,public_id')]
            own=db.execute('SELECT * FROM winter_tree_2027 WHERE account=?',(student,)).fetchone() if student else None
            return reply(dict(items=items,mine=detail(own) if own else None,student=bool(student),moderate=moderator,
                              bank=BANK,wishes=WISHES,active=active))
    if not (student or moderator) or not community.allowed_origin(env):return reply({},'403 Forbidden')
    if (env.get('CONTENT_TYPE') or '').split(';')[0].strip().lower()!='application/json':
        return reply({},'415 Unsupported Media Type')
    try:
        d=community.data(env,2048)
        op=d.get('action')
        if op not in ('save','remove'):raise ValueError()
        if op=='save':
            if not student or not active:return reply({},'403 Forbidden')
            values=validate(d)
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE')
            if op=='remove':
                if not isinstance(d.get('id'),str):raise ValueError()
                row=db.execute('SELECT * FROM winter_tree_2027 WHERE public_id=?',(d['id'],)).fetchone()
                if not row or (row['account']!=student and not moderator):return reply({},'403 Forbidden')
            else:
                row=db.execute('SELECT * FROM winter_tree_2027 WHERE account=?',(student,)).fetchone()
            if d.get('version')!=(row['version'] if row else None):
                return reply({},'409 Conflict')
            if op=='remove':
                db.execute('DELETE FROM winter_tree_2027 WHERE public_id=?',(d['id'],))
                return reply({'ok':True})
            if row and row['public_id']!=d.get('id'):return reply({},'409 Conflict')
            key=row['public_id'] if row else secrets.token_hex(12)
            db.execute("""INSERT INTO winter_tree_2027(account,public_id,toy,tone,caption,wish,version,updated)
                       VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(account) DO UPDATE SET
                       toy=excluded.toy,tone=excluded.tone,caption=excluded.caption,wish=excluded.wish,
                       version=excluded.version,updated=excluded.updated""",
                       (student,key,*values,secrets.token_hex(12),time.time_ns()//1_000_000))
            return reply({'ok':True,'id':key})
    except (TypeError,ValueError,UnicodeError,RecursionError):
        return reply({},'400 Bad Request')

def panel(*,moderate=False):
    import appearance
    cfg=appearance.settings()
    if not moderate and (not appearance.active(cfg) or not cfg['students']):return ''
    text='Игрушки на общей ёлке' if moderate else 'Общая ёлка'
    return ('<div class="winter-public-link"><button type="button" id="wg-launch">'
            '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.7"><path d="m12 1-6 8h3l-5 6h4l-6 5h20l-6-5h4l-5-6h3zM12 20v3"/></svg>'
            +text+'</button></div>'+(p.ROOT/'winter-gallery.html').read_text())

