import disk_portal
import backup_runtime
import base64
import html
import io
import os
import secrets
import time
from http.cookies import SimpleCookie, CookieError
from urllib.parse import parse_qs

import admin
import portal as p
import management
import admin_domain
import prompt_lobby
import test_access
import auth_guard
import owner_accounts

ADMINS = (owner_accounts.OWNER,)
COOKIE = "__Host-kab205-admin"


def setup():
    p.initialize()
    auth_guard.setup()
    with p.database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS module_settings(id INTEGER PRIMARY KEY, visible INTEGER NOT NULL);
            INSERT OR IGNORE INTO module_settings VALUES(1,1);
            CREATE TABLE IF NOT EXISTS administrators(login TEXT PRIMARY KEY, invitation TEXT, salt BLOB, verifier BLOB);
            CREATE TABLE IF NOT EXISTS admin_claims(code TEXT PRIMARY KEY, login TEXT NOT NULL, salt BLOB NOT NULL, verifier BLOB NOT NULL, expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS admin_sessions(token TEXT PRIMARY KEY, login TEXT NOT NULL REFERENCES administrators(login), expires INTEGER NOT NULL);
        """)
        for login in ADMINS:
            db.execute("INSERT OR IGNORE INTO administrators(login) VALUES(?)",(login,))
            # Preserve single-use invitations until successful activation.
    owner_accounts.setup()
    import communications
    communications.setup()
    admin.ADMIN_AUTH = b"Basic " + base64.b64encode(secrets.token_bytes(32))


def screen(start, stage="", login="", invite="", error="", status="200 OK"):
    if stage != "activate":
        return p.auth_page(start,error=error,status=status,data={"email":login})
    login, error = map(html.escape,(login, error))
    invite_field = '<input type="hidden" name="invite" value="'+html.escape(invite,quote=True)+'">'
    first = stage == "activate"
    title = "Создайте пароль" if first else "Вход в кабинет"
    message = f'<p role="alert" class="error">{error}</p>' if error else ""
    repeat = '<label>Повторите пароль<input type="password" name="repeat" autocomplete="new-password" required></label>' if first else ""
    form = f"""<main class="auth"><aside class="cover">
    
    <div class="art" aria-hidden="true"></div><div class="cover-copy"><h2 class="auth-course-title"><span>Учебный портал</span><span>колледжа</span></h2><p>Направления ИИ и ИС</p></div></aside>
    <section class="form-area"><div class="form-wrap"><h1>{title}</h1>{message}
    <form method="post" action="/admin/login">
    <label>Логин<input name="login" autocomplete="username" required maxlength="80" value="{login}" {'readonly' if first else ''}></label>
    <div id="passwords"><label>{'Новый пароль' if first else 'Пароль'}<input type="password" name="password" autocomplete="{'new-password' if first else 'current-password'}" required></label>{repeat}</div>
    {invite_field}<input type="hidden" name="stage" value="{'activate' if first else 'password'}">
    <button type="submit">{'Сохранить пароль и войти' if first else 'Войти'}</button></form>
    </div></section></main>{p.password_tools}"""
    return p.response(start,p.page(title,form),status,headers=[('Cache-Control','no-store, private'),('Referrer-Policy','same-origin')])


def community_application(env,start):
    disk=disk_portal.route(env,start)
    if disk is not None:return disk
    # Enforce viewer boundaries before legacy, media and backup routers too.
    active=management.identity(env)
    staff=owner_accounts.profile(active['login']) if active else None
    if staff and staff['role']=='external':
        path=env.get('PATH_INFO','/')
        params=parse_qs(env.get('QUERY_STRING',''),keep_blank_values=True)
        forbidden=(path.startswith('/admin') and path!='/admin/logout') or path.startswith('/module-media/') or path in ('/profile','/my-progress','/progress','/activity') or any(k in params for k in ('student','account','account_id','event'))
        if forbidden:return p.response(start,'Доступ запрещён','403 Forbidden')
    return backup_runtime.wrap(env,start,lambda e,s:auth_guard.application(e,s,core_application))


def core_application(env,start):
    testing=test_access.route(env,start)
    if testing is not None:return testing
    if env.get('PATH_INFO')=='/student/valentines' and env.get('HTTP_HOST') in ('kab205.test','www.kab205.test'):
        import valentines
        return valentines.route(env,start)
    if env.get('PATH_INFO')=='/winter-27/tree' and env.get('HTTP_HOST') in ('kab205.test','admin.kab205.test','www.kab205.test'):
        import winter_gallery
        return winter_gallery.route(env,start)
    if env.get('PATH_INFO','').startswith('/winter-27/') and env.get('HTTP_HOST') in ('kab205.test','admin.kab205.test','www.kab205.test'):
        import appearance
        return appearance.bauble(env,start)
    routed=admin_domain.route(env,start)
    if routed is not None:return routed
    import module_policy
    policy=module_policy.route(env,start)
    if policy is not None:return policy
    if env.get('PATH_INFO') in prompt_lobby.ROUTES:
        return prompt_lobby.route(env,start)
    if env.get("PATH_INFO")=="/admin/attendance" and env["REQUEST_METHOD"]=="POST":
        from community import allowed_origin
        env=dict(env, **{"attendance.same_origin":allowed_origin(env)})
    host = env.get("HTTP_HOST", "").lower()
    origin = env.get("HTTP_ORIGIN", "")
    if host in ("kab205.test", "www.kab205.test", "admin.kab205.test", p.ORIGIN.removeprefix("https://")):
        same_origin = origin in ("https://" + host, "https://" + host + ":2053")
        browser_local = origin in ("", "null") and env.get("HTTP_SEC_FETCH_SITE") == "same-origin"
        if same_origin or browser_local:
            env = dict(env, HTTP_ORIGIN=p.ORIGIN)
        elif env["REQUEST_METHOD"] == "POST":
            return p.response(start, "Откройте страницу входа заново.", "403 Forbidden")
    import communications
    communication = communications.route(env,start,management.identity(env))
    if communication is not None:return communication
    path = env["PATH_INFO"]
    if path.startswith(("/admin/academics","/admin/my-password","/admin/module-card/","/admin/student/","/admin/courses/","/admin/password-requests","/admin/modules","/admin/students","/admin/student-settings/","/admin/staff","/admin/groups/","/modules/custom/")) or path in ("/admin/attendance","/","/login","/modules","/modules/python","/admin","/admin/module","/admin/export","/recover","/profile","/my-progress","/progress","/activity","/python-checks","/exercise-time") and not (path=="/login" and env["REQUEST_METHOD"]=="POST"):
        return management.application(env,start,legacy_application)
    return legacy_application(env,start)


def legacy_application(env,start):
    path = env["PATH_INFO"]
    host = env.get("HTTP_HOST","").lower()

    if path == "/login/mode":
        n = env.get("CONTENT_LENGTH","")
        if env["REQUEST_METHOD"] != "POST" or env.get("HTTP_ORIGIN") != p.ORIGIN or not n.isdecimal() or not 0 < int(n) <= 1024:
            return p.response(start,b"","400 Bad Request")
        ident = parse_qs(env["wsgi.input"].read(int(n)).decode(errors="replace")).get("login",[""])[0].strip().casefold()
        ident = {"staffalias":"staffmember"}.get(ident,ident)
        with p.database() as db:
            staff = owner_accounts.profile(ident,db)
            first = db.execute("SELECT 1 FROM administrators WHERE login=? AND verifier IS NULL",(ident,)).fetchone()
        mode = "password"
        if not staff or not staff["disabled"]:
            mode = "key" if staff and staff["key_enabled"] else "setup" if first else "password"
        return p.response(start,mode,content_type="text/plain")
    if path == "/login/setup":
        query=parse_qs(env.get('QUERY_STRING',''))
        requested=query.get('login',[''])[0];invite=query.get('invite',[''])[0]
        if requested and invite:
            with p.database() as db:
                record=db.execute('SELECT invitation,verifier FROM administrators WHERE login=?',(requested,)).fetchone()
                profile=owner_accounts.profile(requested,db)
            if record and record['verifier'] is None and record['invitation'] and secrets.compare_digest(record['invitation'],p.digest(invite)) and profile and not profile['disabled'] and not profile['key_enabled']:
                return screen(start,'activate',requested,invite=invite)
            return p.auth_page(start,error='Ссылка недействительна или уже использована. Войдите по паролю или запросите новую ссылку у старшего администратора.')
        return p.auth_page(start,error='Для первого входа откройте одноразовую ссылку от старшего администратора.')
    if path == "/login" and env["REQUEST_METHOD"] == "POST":
        size = env.get("CONTENT_LENGTH","")
        if size.isdecimal() and 0 < int(size) <= 8192:
            raw = env["wsgi.input"].read(int(size))
            env = dict(env)
            env["wsgi.input"] = io.BytesIO(raw)
            fields = parse_qs(raw.decode("utf-8",errors="replace"))
            login = fields.get("email", [""])[0].strip().casefold()
            login = {"staffalias":"staffmember"}.get(login,login)
            if owner_accounts.known(login):
                if env.get("HTTP_ORIGIN") != p.ORIGIN:
                    return p.response(start,b"","403 Forbidden")
                with p.database() as db:
                    row = db.execute("SELECT verifier FROM administrators WHERE login=?",(login,)).fetchone()
                    staff = owner_accounts.profile(login,db)
                if staff and staff["disabled"]:
                    return p.auth_page(start,error="Проверьте логин и пароль.",data={"email":login},status="400 Bad Request")
                if not row["verifier"] and not (staff and staff["key_enabled"]):
                    return p.auth_page(start,error='Для первого входа откройте одноразовую ссылку от старшего администратора.',data={'email':login})
                password = fields.get("password", [""])[0]
                if not password:
                    return screen(start,"password",login)
                from urllib.parse import urlencode
                raw = urlencode(dict(stage="password", login=login, password=password)).encode()
                env.update(PATH_INFO="/admin/login",CONTENT_LENGTH=str(len(raw)))
                env["wsgi.input"] = io.BytesIO(raw)
                return application(dict(env, HTTP_ORIGIN="https://" + host),start)
    if path not in ("/admin","/admin/login","/admin/logout"):
        return admin.application(env,start)
    cookies = SimpleCookie()
    try:
        cookies.load(env.get("HTTP_COOKIE",""))
    except CookieError:
        pass
    cookie = cookies.get(COOKIE)
    token = p.digest(cookie.value if cookie else "")
    with p.database() as db:
        active = db.execute("SELECT login FROM admin_sessions WHERE token=? AND expires>?",(token,time.time())).fetchone()
    if env["REQUEST_METHOD"] == "POST" and env.get("HTTP_ORIGIN") != p.ORIGIN:
        return p.response(start,b"","403 Forbidden")
    if path == "/admin/logout" and env["REQUEST_METHOD"] == "POST":
        with p.database() as db:
            db.execute("DELETE FROM admin_sessions WHERE token=?",(token,))
        return p.redirect(start,"/login" if admin_domain.ADMIN==admin_domain.MAIN else "/signed-out",f"{COOKIE}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict")
    if active and path == "/admin":
        env = dict(env,HTTP_AUTHORIZATION=admin.ADMIN_AUTH.decode())
        return admin.application(env,start)
    if path != "/admin/login" or env["REQUEST_METHOD"] != "POST":
        return p.auth_page(start) if path != "/admin" else screen(start)
    size = env.get("CONTENT_LENGTH","")
    if not size.isdecimal() or int(size)>4096 :
        return screen(start,status="429 Too Many Requests",error="Слишком много попыток. Попробуйте позже.")
    data = {k:v[0] for k,v in parse_qs(env["wsgi.input"].read(int(size)).decode()).items()}
    login = data.get("login","").strip().casefold()
    login = {"staffalias":"staffmember"}.get(login,login)
    stage = data.get("stage","")
    with p.database() as db:
        db.execute("BEGIN IMMEDIATE")
        user = db.execute("SELECT * FROM administrators WHERE login=?",(login,)).fetchone()
        password = data.get("password","")
        staff = owner_accounts.profile(login,db)
        now = int(time.time())
        expires = now + 28800
        if not user or staff and staff["disabled"]:
            return p.auth_page(start,error="Проверьте логин и пароль.",data={"email":login},status="400 Bad Request")
        if staff and staff["key_enabled"]:
            if stage != "password" or not owner_accounts.check_key(staff,password,now):
                return p.auth_page(start,error="Проверьте логин и пароль.",data={"email":login},status="400 Bad Request")
            _, key_expires = owner_accounts.current_key(staff,now)
            expires = min(expires,key_expires)
        elif stage == "activate" and not user["verifier"]:
            if not user['invitation'] or not secrets.compare_digest(user['invitation'],p.digest(data.get('invite',''))):
                return p.response(start,'Используйте одноразовую ссылку от старшего администратора.','403 Forbidden')
            error = p.new_password_error(password, data.get("repeat",""))
            if error:
                return screen(start,"activate",login,invite=data.get("invite",""),error=error)
            salt = secrets.token_bytes(16)
            db.execute("UPDATE administrators SET salt=?,verifier=?,invitation=NULL WHERE login=? AND verifier IS NULL",(salt,p.password_hash(password,salt),login))
            db.execute("DELETE FROM admin_claims WHERE login=?",(login,))
        elif not (stage=="password" and user and user["verifier"] and secrets.compare_digest(user["verifier"],p.password_hash(password,user["salt"]))):
            return p.auth_page(start,error="Проверьте логин и пароль.",data={"email":login},status="400 Bad Request")
        fresh = secrets.token_urlsafe(32)
        db.execute("DELETE FROM admin_sessions WHERE expires<=?",(time.time(),))
        db.execute("INSERT INTO admin_sessions VALUES(?,?,?)",(p.digest(fresh),login,expires))
    return admin_domain.finish_login(env,start,login,fresh)


def application(env,start):
    import academic
    academic.roll()
    if env.get("REQUEST_METHOD") == "HEAD":
        body = application(dict(env, REQUEST_METHOD="GET"), start)
        close = getattr(body, "close", None)
        if close: close()
        return []
    import community
    import site_security
    return site_security.wrap(env,start,lambda e,s:community.wrap(e,s,community_application))

if __name__=="__main__":
    setup()
    management.setup()
    import academic
    academic.setup()
    prompt_lobby.setup()
    import attendance
    attendance.setup()
    disk_portal.setup()
    import community
    community.setup()
    import site_security
    site_security.setup()
    admin_domain.setup()
    with p.make_server("127.0.0.1",int(os.environ.get("KAB205_PORT","18085")),application,server_class=p.PortalServer) as server:
        attendance.start_worker()
        server.serve_forever()
