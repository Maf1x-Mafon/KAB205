import base64
import hmac
import html
import secrets
from urllib.parse import parse_qs

import portal as p


def enabled(db):
    return db.execute("SELECT visible FROM module_settings WHERE id=1").fetchone()[0]


def setup():
    p.initialize()
    with p.database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS module_settings(id INTEGER PRIMARY KEY, visible INTEGER NOT NULL);
            INSERT OR IGNORE INTO module_settings VALUES(1,1);
        """)
    path = p.DB_PATH.parent / "admin-password"
    if not path.exists():
        with path.open("x") as f:
            f.write(secrets.token_urlsafe(30))
    return path.read_text().strip()


def render(start, notice=""):
    with p.database() as db:
        rows = db.execute("""
            SELECT roster.id, group_code, name, accounts.email FROM roster
            LEFT JOIN accounts ON accounts.roster_id=roster.id ORDER BY group_code, search_name
        """).fetchall()
        visible = enabled(db)
    body = '<main class="catalog"><form action="/admin/logout" method="post"><button>Выйти</button></form><h1>Управление кабинетом</h1>'
    if notice:
        body += "<p>" + html.escape(notice) + "</p>"
    action = "Скрыть" if visible else "Открыть"
    body += f'<h2>Базовый Python</h2><form method="post"><input type="hidden" name="visible" value="{int(not visible)}"><button>{action} модуль</button></form><hr><h2>Студенты</h2><table><tr><th>Группа</th><th>Студент</th><th>Доступ</th></tr>'
    for row in rows:
        control = html.escape(row["email"]) if row["email"] else "Не зарегистрирован"
        body += f'<tr><td>{html.escape(row["group_code"])}</td><td>{html.escape(row["name"])}</td><td>{control}</td></tr>'
    return p.response(start, p.page("Управление", body + "</table></main>"))


def application(env, start):
    import courses
    path = env["PATH_INFO"]
    if path == "/admin":
        supplied = env.get("HTTP_AUTHORIZATION", "")
        if not hmac.compare_digest(supplied.encode(), ADMIN_AUTH):
            if not p.limit(env):
                return p.response(start, b"", "429 Too Many Requests")
            return p.response(start, b"", "401 Unauthorized", headers=[("WWW-Authenticate",'Basic realm="Kab205"')])
        if env["REQUEST_METHOD"] == "GET":
            return render(start)
        if env["REQUEST_METHOD"] != "POST" or env.get("HTTP_ORIGIN") != p.ORIGIN:
            return p.response(start, b"", "403 Forbidden")
        n = env.get("CONTENT_LENGTH","")
        if not n.isdecimal() or int(n)>256:
            return p.response(start, b"", "400 Bad Request")
        form = parse_qs(env["wsgi.input"].read(int(n)).decode("ascii"))
        with p.database() as db:
            if form.get("visible") in (["0"],["1"]):
                db.execute("UPDATE module_settings SET visible=? WHERE id=1",(int(form["visible"][0]),))
        return p.redirect(start,"/admin")
    if path=="/modules/python" and p.user_for(p.get_cookie(env)):
        with p.database() as db:
            if not enabled(db):return p.redirect(start,"/modules")
    return p.application(env,start)


if __name__ == "__main__":
    ADMIN_AUTH = b"Basic " + base64.b64encode(("staffmember:"+setup()).encode())
    with p.make_server("127.0.0.1",18085,application,server_class=p.PortalServer) as server:
        server.serve_forever()
