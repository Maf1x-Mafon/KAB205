import argparse
import module_media
import card_design
import hashlib
import gzip
import portal_render
import html
import io
import json
import os
import re
import secrets
import sqlite3
import time
import unicodedata
from contextlib import contextmanager
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs
from wsgiref.simple_server import WSGIServer, make_server

ROOT = Path(__file__).resolve().parent
ORIGIN = os.environ.get("KAB205_ORIGIN", "https://kab205.test")
SECURE = ORIGIN.startswith("https://")
COOKIE = "__Host-kab205" if SECURE else "kab205_dev"
WEEK = 7 * 86400
DB_PATH = Path(os.environ.get("KAB205_DB", ROOT / "private" / "portal.sqlite3"))
GROUPS = ("ИИ-116", "ИИ-126", "ИИ-136", "ИИ-156", "ИИ-166")
STYLE = (ROOT / "portal.css").read_bytes()
STYLE_VERSION = hashlib.sha256(STYLE).hexdigest()[:16]
STYLE_GZ = gzip.compress(STYLE,compresslevel=6,mtime=0)
MODULE_PATH = ROOT / "python.html"
MARKER = b"__KAB205_IDENTITY__"


@contextmanager
def database():
    db = sqlite3.connect(DB_PATH, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            yield db
    finally:
        db.close()


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().replace("ё", "е").split())


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def new_password_error(password, repeat):
    if not password.strip():
        return "Введите пароль."
    if password != repeat:
        return "Введённые пароли не совпадают."
    value = password.strip().casefold()
    common = {"password", "password1", "password123", "passw0rd", "пароль", "пароль123", "admin", "admin123", "qwerty123", "qwerty12345", "letmein"}
    rows = ("012345678901", "abcdefghijklmnopqrstuvwxyz", "qwertyuiop", "asdfghjkl", "zxcvbnm", "йцукенгшщзхъ", "фывапролджэ", "ячсмитьбю")
    sequence = len(value) >= 3 and any(value in row or value in row[::-1] for row in rows)
    repeated = len(value) >= 2 and len(set(value)) == 1
    if value in common or sequence or repeated:
        return "Этот пароль легко угадать. Выберите другой."
    return ""


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


def initialize():
    os.umask(0o077)
    DB_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with database() as db:
        db.executescript("""
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS groups (code TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS roster (
                id INTEGER PRIMARY KEY,
                group_code TEXT NOT NULL REFERENCES groups(code),
                name TEXT NOT NULL,
                search_name TEXT NOT NULL,
                invite TEXT UNIQUE,
                UNIQUE(group_code, search_name)
            );
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY,
                roster_id INTEGER NOT NULL UNIQUE REFERENCES roster(id),
                email TEXT NOT NULL UNIQUE,
                salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                account_id INTEGER NOT NULL REFERENCES accounts(id),
                expires INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS attempts (
                source TEXT PRIMARY KEY,
                window INTEGER NOT NULL,
                count INTEGER NOT NULL
            );
        """)
        db.executemany("INSERT OR IGNORE INTO groups VALUES (?)", ((group,) for group in GROUPS))
        if (ROOT/"roster.txt").is_file() and not db.execute("SELECT 1 FROM roster LIMIT 1").fetchone():
            for line in (ROOT / "roster.txt").read_text(encoding="utf-8").splitlines():
                if line.startswith("["):
                    group = line[1:-1]
                elif line:
                    db.execute(
                        "INSERT OR IGNORE INTO roster(group_code,name,search_name) VALUES (?,?,?)",
                        (group, line, normalized(line)),
                    )



def get_cookie(env):
    cookie = SimpleCookie()
    try:
        cookie.load(env.get("HTTP_COOKIE", ""))
    except CookieError:
        return ""
    token = cookie.get(COOKIE)
    return token.value if token else ""


def set_cookie(value, age):
    return f"{COOKIE}={value}; Path=/; Max-Age={age}; HttpOnly; SameSite=Lax" + ("; Secure" if SECURE else "")


def user_for(token):
    if not token:
        return None
    with database() as db:
        return db.execute("""
            SELECT roster.name, roster.group_code, accounts.id AS account_id
            FROM sessions JOIN accounts ON accounts.id = sessions.account_id
            JOIN roster ON roster.id = accounts.roster_id
            WHERE sessions.token_hash = ? AND sessions.expires > ? AND NOT EXISTS(SELECT 1 FROM student_access sa WHERE sa.roster=roster.id AND sa.blocked=1)
        """, (digest(token), time.time())).fetchone()


def session_for(db, account):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires <= ?", (time.time(),))
    db.execute("INSERT INTO sessions VALUES (?,?,?)", (digest(token), account, int(time.time()) + WEEK))
    return token


def limit(env):
    source = env.get("HTTP_X_REAL_IP") or env.get("REMOTE_ADDR", "")
    window = int(time.time()) // 300
    with database() as db:
        db.execute("DELETE FROM attempts WHERE window < ?", (window - 1,))
        row = db.execute("""
            INSERT INTO attempts VALUES (?,?,1)
            ON CONFLICT(source) DO UPDATE SET
                count = CASE WHEN window = excluded.window THEN count + 1 ELSE 1 END,
                window = excluded.window
            RETURNING count
        """, (source, window)).fetchone()
        return row[0] <= 24


def response(start, body, status="200 OK", content_type="text/html; charset=utf-8", headers=()):
    if status.startswith(('4','5')) and content_type.startswith('text/html') and isinstance(body,(str,bytes)):
        text=body.decode('utf-8',errors='replace') if isinstance(body,bytes) else body
        if '<html' not in text.lower():
            body=page('Сообщение', '<main class="catalog"><section class="profile-card" role="alert"><h1>Сообщение</h1><p>'+html.escape(text)+'</p><a class="button" href="/modules">К модулям</a></section></main>', placeholder=True)
    binary = body.encode() if isinstance(body, str) else body
    parts = (binary,) if isinstance(binary, bytes) else binary
    response_headers = [
        ("Content-Type", content_type),
        ("Content-Length", str(sum(map(len, parts)))),
        ("Cache-Control", "no-store"),
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "SAMEORIGIN"),
        ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
        ("Referrer-Policy", "same-origin"),
        ("Content-Security-Policy",
         "default-src 'none'; script-src 'unsafe-inline'; connect-src 'self'; style-src 'self' 'unsafe-inline'; "
         "img-src 'self' data:; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"),
    ]
    override={key.lower() for key,value in headers}
    start(status,[(key,value) for key,value in response_headers if key.lower() not in override]+list(headers))
    return parts


def redirect(start, path, cookie=None):
    headers = [("Location", path)]
    if cookie is not None:
        headers.append(("Set-Cookie", cookie))
    return response(start, b"", "303 See Other", headers=headers)


def page(title, body, *, module=False, staff_appearance=False, placeholder=False):
    import status_pages
    import appearance, course_icons
    if '<main class="auth">' in body:
        body=appearance.entry(body)
    if 'data-page="admin"' in body and any(x in body for x in ('/admin/groups/', 'class="admin-module-grid"')):
        import module_policy
        body=re.sub(r'(</h1>)',lambda match:match[0]+module_policy.link(),body,count=1)
    title=html.escape(title)
    theme=(ROOT / "theme-runtime.html").read_text()
    body+=(ROOT / "event-layout.html").read_text()
    body+=(ROOT / "custom-controls.html").read_text()
    body+=(ROOT / "mobile-ui.html").read_text()
    body+=(ROOT / "communications.html").read_text()
    logo = '<img class="college" src="/college.png" alt="Московский колледж «Царицыно»">'
    body = re.sub(r'<div class="art"[^>]*>.*?</div>', logo, body)
    if body.startswith('<main class="catalog">'):
        body = '<header class="top">'+logo+'</header>'+body
    import community
    body=community.decorate(body)
    footer=(ROOT/"site-footer.html").read_text()
    if module:footer=re.sub(r'<footer class="site-footer">.*?</footer>','',footer,flags=re.S)
    body+=footer
    body+=(ROOT/"footer-interaction.html").read_text()
    body+=(ROOT/"security-ui.html").read_text()
    body+=(ROOT/"mobile-polish.html").read_text()
    if 'class="admin-module-grid"' in body or 'class="catalog student-dashboard"' in body:
        body+=(ROOT/"catalog-tools.html").read_text()
    if 'class="group-course-line"' in body:
        body+=(ROOT/"progress-slider.html").read_text()
    winter_icon='<main class="auth winter-entry">' in body
    if module:
        if '<iframe class="course-frame"' not in body:
            body+=appearance.decor(module=True)
    elif ('<header class="admin-header unified-header"' in body or '<header class="admin-header">' in body):
        ribbon=appearance.decor(cards='class="admin-module-grid"' in body or 'class="catalog student-dashboard"' in body)
        winter_icon=bool(ribbon) and 'data-festival' not in ribbon
        body+=ribbon

    initial_css=body_attrs=''
    if '<header class="admin-header unified-header"' in body or any(marker in body for marker in ('class="year-grid"', 'class="admin-module-grid"', 'class="catalog student-dashboard"')):
        initial_css,body,theme,body_attrs=portal_render.catalog(body,theme)
    return f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8">{theme}
<meta name="viewport" content="width=device-width, initial-scale=1">
{status_pages.GLOBE if placeholder else course_icons.brand(winter_icon)}<title>{title} — Колледж «Царицыно»</title><link rel="stylesheet" href="/portal.css?v={STYLE_VERSION}">{initial_css}
</head><body{body_attrs}>{body}</body></html>"""


login_mode = """<script>
(()=>{
 const f=document.querySelector('form[action="/login"],form[action="/student/login"]'), name=f.elements.email, pw=f.elements.password;
 const label=pw.labels[0], box=pw.parentElement;
 let timer,version=0;
 function update(){
   const value=name.value.trim(), id=++version;
   clearTimeout(timer);
   function display(mode){
     const first=mode==='setup', key=mode==='key';
     label.hidden=box.hidden=pw.disabled=first;
     label.style.display=first?'none':'';
     const text=Array.from(label.childNodes).find(node=>node.nodeType===Node.TEXT_NODE);
     if(text) text.textContent=key?'Введите персональный ключ':'Пароль';
     pw.placeholder=key?'Введите персональный ключ':'Пароль';
     pw.autocomplete=key?'off':'current-password';
     if(first) pw.value='';
   }
   display('password');
   if(value.length<3 || value.includes('@')) return;
   timer=setTimeout(async()=>{
     try{
       const r=await fetch('/login/mode',{method:'POST',body:new URLSearchParams({login:value}),cache:'no-store'});
       const mode=await r.text();
       if(id===version && r.ok && name.value.trim()===value) display(mode);
     }catch{}
   },220);
 }
 name.addEventListener('input',update);
 name.addEventListener('change',update);
 window.addEventListener('pageshow',update);
 pw.required=false;
 update();
})();
</script>"""


password_tools = """<script>
for(const [index,input] of [...document.querySelectorAll('input[type=password]')].entries()){

 const box=document.createElement('div'), toggle=document.createElement('button');
 box.className='secret'; input.parentElement.after(box);
 input.id='field-'+input.name+'-'+index; input.parentElement.htmlFor=input.id;
 toggle.type='button'; toggle.textContent='Показать';
 toggle.setAttribute('aria-controls',input.id);
 toggle.onclick=()=>{const show=input.type==='password'; input.type=show?'text':'password';toggle.textContent=show?'Скрыть':'Показать';};
 box.append(input,toggle);
}
</script>"""


group_picker='<style>\n#registration-groups:not([hidden]){display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2px 6px;max-height:min(370px,60dvh);overscroll-behavior:contain;overflow-y:auto;box-sizing:border-box}\n#registration-groups.open-above{top:auto;bottom:calc(100% + 8px)}\n#registration-groups button{min-width:0;min-height:44px;white-space:normal;overflow-wrap:anywhere;line-height:1.2;padding:10px 12px;border-radius:8px}\n#registration-groups .new-track{grid-column:1}\n#registration-groups button:focus-visible{outline:2px solid currentColor;outline-offset:-4px}\n</style><script>\n(()=>{\n const select=document.querySelector(\'select[name="group"]\');if(!select)return;\n const label=select.closest(\'label\'),wrap=document.createElement(\'div\'),button=document.createElement(\'button\'),list=document.createElement(\'div\'),error=document.createElement(\'span\');\n wrap.className=\'group-picker\';button.type=\'button\';button.className=\'group-trigger\';\n button.setAttribute(\'aria-haspopup\',\'listbox\');button.setAttribute(\'aria-expanded\',\'false\');\n list.className=\'group-options\';list.id=\'registration-groups\';list.setAttribute(\'role\',\'listbox\');list.setAttribute(\'aria-label\',\'Учебная группа\');list.hidden=true;\n button.setAttribute(\'aria-controls\',list.id);error.className=\'group-error\';error.setAttribute(\'role\',\'status\');\n label.append(wrap,error);wrap.append(button,list);select.classList.add(\'group-native\');select.tabIndex=-1;\n const entries=[...select.options].filter(o=>o.value);\n function current(){button.textContent=select.selectedOptions[0]?.textContent||\'Выберите группу\';list.querySelectorAll(\'[role=option]\').forEach(o=>o.setAttribute(\'aria-selected\',String(o.dataset.value===select.value)));}\n function close(){list.hidden=true;button.setAttribute(\'aria-expanded\',\'false\');}\n let previousTrack=\'\';\n function place(){\n  if(list.hidden)return;\n  const r=button.getBoundingClientRect(),vp=window.visualViewport;\n  const top=(vp?.offsetTop||0),height=vp?.height||innerHeight;\n  const above=r.top-top-14,below=height+top-r.bottom-14;\n  const want=Math.min(370,list.scrollHeight+2);\n  const up=below<want&&above>below;\n  list.classList.toggle(\'open-above\',up);\n  list.style.maxHeight=Math.max(98,Math.min(want,up?above:below))+\'px\';\n }\n function open(){\n  list.hidden=false;button.setAttribute(\'aria-expanded\',\'true\');\n  place();\n  const active=list.querySelector(\'[aria-selected=true]\')||list.firstElementChild;\n  active?.focus({preventScroll:true});\n  active?.scrollIntoView({block:\'nearest\',behavior:\'instant\'});\n }\n window.addEventListener(\'resize\',place);\n window.visualViewport?.addEventListener(\'resize\',place);\n for(const option of entries){\n  const item=document.createElement(\'button\');item.type=\'button\';item.setAttribute(\'role\',\'option\');item.dataset.value=option.value;item.textContent=option.textContent;item.tabIndex=-1;\n  const track=option.value.match(/^[0-9]*([А-ЯЁA-Z]+)/i)?.[1]||\'\';\n  if(previousTrack&&track!==previousTrack)item.classList.add(\'new-track\');\n  previousTrack=track;\n  item.onclick=()=>{select.value=option.value;select.dispatchEvent(new Event(\'change\',{bubbles:true}));error.textContent=\'\';button.removeAttribute(\'aria-invalid\');current();close();button.focus();};list.append(item);\n }\n button.onclick=()=>list.hidden?open():close();\n button.onkeydown=e=>{if([\'ArrowDown\',\'ArrowUp\',\'Enter\',\' \'].includes(e.key)){e.preventDefault();open();}};\n list.onkeydown=e=>{\n  const items=[...list.children],index=items.indexOf(document.activeElement);\n  if(e.key===\'Escape\'){e.preventDefault();close();button.focus();}\n  if(e.key===\'Tab\')close();\n  if([\'ArrowDown\',\'ArrowUp\',\'ArrowLeft\',\'ArrowRight\',\'Home\',\'End\'].includes(e.key)){e.preventDefault();let next=e.key===\'Home\'?0:e.key===\'End\'?items.length-1:(index+([\'ArrowDown\',\'ArrowRight\'].includes(e.key)?1:-1)+items.length)%items.length;items[next].focus();}\n };\n document.addEventListener(\'pointerdown\',e=>{if(!wrap.contains(e.target))close();});\n wrap.addEventListener(\'focusout\',()=>setTimeout(()=>{if(!wrap.contains(document.activeElement))close();},0));\n select.addEventListener(\'invalid\',e=>{e.preventDefault();error.textContent=\'Выберите свою группу.\';button.setAttribute(\'aria-invalid\',\'true\');button.focus();});\n select.addEventListener(\'change\',current);current();\n})();\n</script>'

def auth_page(start, register=False, error="", status="200 OK", data=None):
    data = data or {}
    title = "Регистрация" if register else "Вход в кабинет"
    feedback = f'<p class="error" role="alert">{html.escape(error)}</p>' if error else ""
    fields = ""
    if register:
        options = '<option value="">Выберите группу</option>'
        for group in GROUPS:
            selected = " selected" if data.get("group") == group else ""
            options += f'<option{selected}>{group}</option>'
        fields = f"""<div class="columns">
<label>Имя<input name="first" autocomplete="given-name" maxlength="80" required value="{html.escape(data.get("first", ""))}"></label>
<label>Фамилия<input name="last" autocomplete="family-name" maxlength="80" required value="{html.escape(data.get("last", ""))}"></label></div>
<label>Группа<select name="group" required>{options}</select></label>"""
    password_type = "new-password" if register else "current-password"
    ending = """
<label>Повторите пароль<input name="repeat" type="password" autocomplete="new-password" required></label>
""" if register else ""
    button = "Зарегистрироваться" if register else "Войти"
    alternate = 'Уже есть аккаунт? <a href="/">Войти</a>' if register else 'Нет аккаунта? <a href="/register">Зарегистрироваться</a><br><a href="/recover">Забыли пароль?</a>'
    heading = f'<div class="registration-heading"><h1>{title}</h1></div>' if register else f'<h1>{title}</h1>'
    admin_switch = password_tools + (group_picker if register else login_mode)
    return response(start, page(title, f"""
<main class="auth">
  <aside class="cover">
    <div class="art" aria-hidden="true"><i></i><i></i><i></i></div>
    <div class="cover-copy"><h2 class="auth-course-title"><span>Учебный портал</span><span>колледжа</span></h2><p>Направления ИИ и ИС</p></div>
  </aside>
  <section class="form-area"><div class="form-wrap">{heading}{feedback}
    <form method="post" action="{'/register' if register else '/student/login' if os.environ.get('KAB205_TEST_MODE')=='1' else '/login'}">{fields}
      <label>{'Электронная почта' if register else 'Логин или электронная почта'}<input type="{'email' if register else 'text'}" name="email" autocomplete="username" maxlength="254"
        required value="{html.escape(data.get("email", ""))}"></label>
      <label>Пароль<input type="password" name="password" autocomplete="{password_type}"
        required></label>{ending}
      <button type="submit">{button}</button>
    </form><p class="alternate">{alternate}</p>
  </div></section>
</main>{admin_switch}"""), status)


def register_account(data):
    first, last = data.get("first", "").strip(), data.get("last", "").strip()
    group = data.get("group", "")
    email = data.get("email", "").strip().casefold()
    password = data.get("password", "")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
        return None, "Проверьте адрес электронной почты."
    error = new_password_error(password, data.get("repeat"))
    if error:
        return None, error
    if not first or not last or len(first) > 80 or len(last) > 80:
        return None, "Проверьте имя и фамилию."
    if group not in GROUPS:
        return None, "Выберите свою группу."
    salt = secrets.token_bytes(16)
    hashed = password_hash(password, salt)
    try:
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            student = db.execute("""
                SELECT id FROM roster WHERE group_code=? AND search_name=? AND NOT EXISTS(SELECT 1 FROM student_access sa WHERE sa.roster=roster.id AND sa.blocked=1)
            """, (group, normalized(last + " " + first))).fetchone()
            if not student:
                return None, "Проверьте имя, фамилию и группу по списку колледжа."
            account = db.execute(
                "INSERT INTO accounts(roster_id,email,salt,password_hash) VALUES (?,?,?,?)",
                (student["id"], email, salt, hashed),
            ).lastrowid
            db.execute("UPDATE roster SET invite=NULL WHERE id=?", (student["id"],))
            return session_for(db, account), ""
    except sqlite3.IntegrityError:
        return None, "Регистрация не удалась. Проверьте данные или попробуйте войти."


def login(data):
    email = data.get("email", "").strip().casefold()
    password = data.get("password", "")
    if not password or len(email) > 254:
        return None
    with database() as db:
        account = db.execute("SELECT * FROM accounts WHERE email=?", (email,)).fetchone()
        candidate = password_hash(password, account["salt"] if account else b"\0" * 16)
        if account and not db.execute("SELECT 1 FROM student_access WHERE roster=? AND blocked=1",(account["roster_id"],)).fetchone() and secrets.compare_digest(candidate, account["password_hash"]):
            return session_for(db, account["id"])
    return None


def modules(start, user, completed=False):
    import management,courses
    with database() as db:
        meta=db.execute("SELECT title,description FROM module_meta WHERE id=1").fetchone()
        visible=db.execute("SELECT visible FROM module_settings WHERE id=1").fetchone()[0]
        row=db.execute("SELECT completed FROM progress WHERE account_id=?",(user["account_id"],)).fetchone()
        import academic
        mine=academic.account_modules(db,user['account_id'])
        visible=visible and 'python' in mine
        results=[(c[0],c[1]) for c in db.execute("SELECT c.id,coalesce(w.completed,0)>=c.lessons FROM extra_courses c LEFT JOIN extra_work w ON w.course=c.id AND w.account=? WHERE c.visible=1",(user['account_id'],)) if c[0] in mine]
        extras=len(results)
        total_done=sum(v for _,v in results)
    n=management.total();count=min(n,row[0] if row else 0);percent=round(100*count/n) if n else 0
    body=f'<header class="top student-top"><a href="/modules"><img class="college" src="/college.png" alt="Колледж Царицыно"></a><div class="student-account"><a class="identity-link" href="/profile"><strong>{html.escape(user["name"])}</strong><span>{html.escape(user["group_code"])}</span></a><div class="account-actions"><a class="nav-button" href="/disk/connect">Материалы</a><a class="nav-button" href="/my-progress">Мой прогресс</a><a class="nav-button" href="/profile">Личный кабинет</a><form action="/logout" method="post"><button class="logout">Выйти</button></form></div></div></header>'
    body+=f'<main class="catalog student-dashboard"><p class="eyebrow">{academic.badge(user["group_code"])} · {html.escape(user["group_code"])}</p><h1>Учебные модули</h1><p class="student-summary">Завершено модулей · <strong>{total_done+int(bool(visible) and count>=n)}</strong> из {extras+int(bool(visible))}</p><div class="cards">'
    import winter_gallery,valentines
    body=body.replace('<div class="cards">',valentines.panel(user['account_id'])+winter_gallery.panel()+'<div class="cards">',1)
    if visible:
        import finish_step
        with database() as db:pending=finish_step.pending_card(db,user['account_id'],'python',n,count)
        status='Уроки пройдены · осталось подтвердить завершение' if pending else f'{count} из {n} уроков · <strong>{percent}%</strong>'
        action='Перейти к итогам' if pending else 'Продолжить' if count else 'Открыть модуль'
        body+=f'<article class="module">{card_design.cover("python",meta["title"],1)}<div class="module-body"><p class="eyebrow">{academic.module_label()}Модуль 1 · {n} уроков</p><h2>{html.escape(meta["title"])}</h2><p>{html.escape(meta["description"])}</p><div class="module-progress"><progress value="{100 if pending else percent}" max="100"></progress><span>{status}</span></div><a class="button" href="/modules/python">{action}</a></div></article>'
    body+=courses.cards(False,user["account_id"])
    if not visible and not extras:body+='<p>Доступных модулей пока нет.</p>'
    return response(start,page("Учебные модули",body+'</div></main>'))



def module_page(start, user):
    if not MODULE_PATH.is_file():
        return response(start, page("Модуль", '<main class="catalog"><h1>Модуль готовится</h1><a href="/modules">К модулям</a></main>', placeholder=True), "503 Service Unavailable")
    administrator = 'account_id' not in user.keys()
    if not administrator:
        import academic
        with database() as db:
            if 'python' not in academic.account_modules(db,user['account_id']) or not db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]:
                return response(start,'Модуль недоступен.','404 Not Found')
        document=module_media.document(MODULE_PATH,'python',user['account_id']).encode()
    else:
        document=module_media.staff_document(MODULE_PATH,'python',user['login']).encode()
    # The portal response supplies the full CSP; legacy offline meta would
    # intersect it and block runtime scripts, workers and externalized media.
    import re
    document=re.sub(rb'<meta\b[^>]*http-equiv=["\']Content-Security-Policy["\'][^>]*>',b'',document,flags=re.I)
    import admin_settings
    if not administrator:
        with database() as db:
            import lesson_grants
            access_policy=lesson_grants.state(db,user['account_id'],'python')
            unlocked=access_policy['through']
            progress=db.execute('SELECT completed FROM progress WHERE account_id=?',(user['account_id'],)).fetchone()
            saved=db.execute('SELECT payload FROM student_work WHERE account_id=?',(user['account_id'],)).fetchone()
            completed=bool(progress and progress[0]>=module_media.lesson_count(MODULE_PATH))
            work=json.loads(saved[0]) if saved else {'completed':progress[0] if progress else 0,'answers':{},'drafts':{},'solutions':{}}
            work['completed']=progress[0] if progress else 0
            work['__revision']=admin_settings.revision(db,user['account_id'],'python')
            if not lesson_grants.any_open(access_policy,work['completed'],module_media.lesson_count(MODULE_PATH)):
                return lesson_grants.waiting(start,user['account_id'],'python',work['__revision'],access_policy,completed)
            import finish_step
            token=finish_step.ready(work,user['account_id'],'python',module_media.lesson_count(MODULE_PATH),work['__revision'])
            if token and lesson_grants.available(access_policy,work['completed'],work['completed']):
                return finish_step.material(start,user['account_id'],'python',work['completed']+1,work['__revision'],token,'Базовый Python')
            if not completed:
                import module_timing
                module_timing.opened(db,user['account_id'],'python')
            if completed:
                import exercise_time
                work['__exercise_times']=exercise_time.read(db,user['account_id'],'python')
        if not completed:
            resume=json.dumps(work,ensure_ascii=False).replace('<','\\u003c')
            document=document.replace(b'</head>',('<script>window.__KAB_RESTORE__='+resume+';</script></head>').encode(),1)
        if completed:
            settings='<script>window.__COURSE_REVIEW__=true;window.__COURSE_COMPLETED__=true;window.__EXERCISE_TIME_REVIEW__=true;window.__COURSE_INITIAL_WORK__='+json.dumps(work,ensure_ascii=False).replace('<','\\u003c')+';window.__EXERCISE_TIMES__='+json.dumps(work['__exercise_times'])+';</script>'
            document=document.replace(b'</head>',settings.encode()+b'</head>',1)
        document=document.replace(b'</head>',('<script>window.__COURSE_UNLOCKED__='+str(unlocked)+';</script></head>').encode(),1)
        document=document.replace(b'const lastUnlocked = Math.min(completed, pages.length - 1);',b'const lastUnlocked = Math.min(Math.max(completed,Number(window.__COURSE_UNLOCKED__)||0), pages.length - 1);')
        document=document.replace(b'    if(data){',b'    if(data){window.__COURSE_UNLOCKED__=Number(data.unlocked)||0;',1)
    if not administrator:
        document=admin_settings.prepare_lesson_access(document.decode(),user['account_id'],access_policy).encode()
        document=document.replace(b'if(response.status===422){notice.textContent=',b"if(response.headers.has('X-Final-Ready')){authPaused=true;courseFinished=true;location.replace(location.pathname);return null;}if(response.headers.has('X-Practice-Gate')){notice.textContent=(await response.json()).error;return null;}if(response.status===422){notice.textContent=")

    import answer_gate,module_completion
    document=answer_gate.prepare(document)
    if not administrator:document=module_completion.python_student(document)
    prefix, suffix = document.split(MARKER)
    prefix=prefix.replace(b'class="profile-required"',b'class="account-ready"',1)
    if not administrator:
        prefix=prefix.replace(b"</head>",b"<style>.export-work{display:none!important}</style></head>",1)
    if administrator:
        prefix=prefix.replace(b"</head>",b"<script>window.__COURSE_ADMIN_PREVIEW__=true;window.__COURSE_ADMIN_OWN__=true;</script></head>",1)
    else:
        prefix=prefix.replace(b"</head>",("<script>window.__COURSE_ACCOUNT_ID__="+str(int(user["account_id"]))+";</script></head>").encode(),1)
    # Hide the legacy draft controls from first paint. The compiler still
    # reads these fields to restore drafts saved by older versions.
    editor_style = (
        b'<style id="single-python-editor">'
        b'.practice-editor[data-editor-key]>:is(label,textarea,.editor-actions),'
        b'.practice-editor[data-editor-key]>.solution-editor>.editor-actions'
        b'{display:none!important}</style>'
    )
    prefix = prefix.replace(b"</head>", editor_style + b"</head>", 1)
    import course_icons
    prefix=prefix.replace(b"</head>",course_icons.icon(1).encode()+b"</head>",1)
    profile = json.dumps({"name": user["name"], "group": user["group_code"]}, ensure_ascii=False)
    if not administrator:
        import attendance
        suffix=suffix.replace(b"</body>",attendance.script(user["account_id"]).encode()+b"</body>",1)
    import appearance,exercise_time
    sidebar=(ROOT/'lesson-sidebar.html').read_bytes()
    decor=appearance.decor(module=True).encode()
    tools=exercise_time.navigation_formats('python',module_media.lesson_count(MODULE_PATH)).encode()+(ROOT/'mobile-ui.html').read_bytes()
    compiler=b'/python-runtime/compiler-ui.js?v=test-answers-1215'
    prefix=prefix.replace(b'</head>',b'<link rel="preload" as="script" href="'+compiler+b'"></head>',1)
    if administrator:
        import review_modules
        prefix,suffix=portal_render.teaching_panel(prefix,suffix,user['name']+' · '+user['group_code'],
            sidebar,decor,tools,review_modules.personal(user,'python').encode())
    else:
        suffix=suffix.replace(b'</body>',sidebar+decor+tools+b'</body>',1)
    suffix=suffix.replace(b'</body>',b'<script src="'+compiler+b'"></script><script>'+(ROOT/'exercise-time.js').read_bytes()+exercise_time.games('python').encode()+b'</script></body>',1)
    suffix=suffix.replace(b"</body>",(ROOT/"editor-assist.html").read_bytes()+b"</body>",1)
    if not administrator:
        end=module_completion.watch('python',user['account_id'],work['__revision'],lesson_grants.stamp(access_policy),completed)+(module_completion.LOCKED if completed else module_completion.NOTE)
        suffix=suffix.replace(b"</body>",end.encode()+b"</body>",1)
    return response(start, (prefix, profile.replace("<", "\\u003c").encode(), suffix),headers=[("Content-Security-Policy", "default-src 'none'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; font-src data:; img-src 'self' data:; connect-src 'self'; frame-src blob: about:; worker-src blob:; form-action 'self'; frame-ancestors 'none'")])


def application(env, start):
    path = env.get("PATH_INFO", "/")
    method = env.get("REQUEST_METHOD", "GET")
    if path.startswith('/python-runtime/'):
        import python_runtime
        return python_runtime.serve(env,start)
    if path.startswith('/module-media/'):
        return module_media.serve(env,start)
    if path.startswith('/card-covers/'):
        return card_design.serve_image(env,start)
    if path == "/college-dark.svg" and method == "GET":
        return response(start,(ROOT / "college-dark.svg").read_bytes(),content_type="image/svg+xml")
    if path == "/college.png" and method == "GET":
        return response(start, (ROOT / "college.png").read_bytes(), content_type="image/png")
    if path == "/portal.css" and method == "GET":
        import python_runtime
        compressed=python_runtime.accepts_gzip(env.get('HTTP_ACCEPT_ENCODING',''))
        headers=[('Vary','Accept-Encoding')]
        if env.get('QUERY_STRING')=='v='+STYLE_VERSION:
            headers.append(('Cache-Control','public, max-age=31536000, immutable'))
        if compressed:headers.append(('Content-Encoding','gzip'))
        return response(start, STYLE_GZ if compressed else STYLE, content_type="text/css; charset=utf-8",headers=headers)
    token = get_cookie(env)
    user = user_for(token)
    if method == "GET":
        if path in ("/", "/login", "/register"):
            return redirect(start, "/modules") if user else auth_page(start, path == "/register")
        if path in ("/modules", "/modules/python"):
            if not user:
                return redirect(start, "/")
            if path == "/modules/python":
                return module_page(start, user)
            return modules(start, user, env.get("QUERY_STRING") == "completed=python")
    if method == "POST" and path in ("/login", "/register", "/logout"):
        if env.get("HTTP_ORIGIN") != ORIGIN:
            return response(start, "Недопустимый источник запроса.", "403 Forbidden", "text/plain; charset=utf-8")
        if path == "/logout":
            with database() as db:
                db.execute("DELETE FROM sessions WHERE token_hash=?", (digest(token),))
            return redirect(start, "/", set_cookie("", 0))
        if user:
            return redirect(start, "/modules")
        size = env.get("CONTENT_LENGTH", "")
        if not size.isdecimal() or not 1 <= int(size) <= 8192:
            return response(start, "Некорректный запрос.", "400 Bad Request", "text/plain; charset=utf-8")
        if path == "/register" and not limit(env):
            return auth_page(start, path == "/register", "Слишком много попыток. Попробуйте через несколько минут.", "429 Too Many Requests")
        try:
            form = parse_qs(env["wsgi.input"].read(int(size)).decode("utf-8"), max_num_fields=12)
            data = {key: values[0] for key, values in form.items()}
        except ValueError:
            return response(start, "Некорректный запрос.", "400 Bad Request", "text/plain; charset=utf-8")
        if path == "/register":
            fresh, error = register_account(data)
        else:
            fresh, error = login(data), "Не удалось войти. Проверьте почту и пароль."
        if fresh:
            import attendance
            attendance.signed_in(fresh)
            return redirect(start, "/modules", set_cookie(fresh, WEEK))
        return auth_page(start, path == "/register", error, "400 Bad Request", data)
    return response(start, page("Страница не найдена", '<main class="catalog"><h1>Страница не найдена</h1><a href="/">В кабинет</a></main>', placeholder=True), "404 Not Found")


class PortalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True
    request_queue_size = 128


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18085)
    args = parser.parse_args()
    initialize()
    with make_server("127.0.0.1", args.port, application, server_class=PortalServer) as server:
        server.serve_forever()
