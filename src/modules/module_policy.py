"""Staff controls for cohort module access and automatic integrity monitoring."""
from html import escape as esc
from urllib.parse import parse_qs, urlencode
import sqlite3
import portal as p

PATH='/admin/module-access'
def enabled(db,course):
    try:
        row=db.execute('SELECT enabled FROM module_integrity WHERE course=?',(course,)).fetchone()
    except sqlite3.OperationalError as error:
        if 'no such table' not in str(error):raise
        return True
    return bool(row[0]) if row else True

def route(env,start):
    if env.get('PATH_INFO')!=PATH:return None
    import management as m,lesson_grants,community,academic,owner_accounts
    if env.get('HTTP_HOST','').lower()!='admin.kab205.test':
        return p.response(start,'','404 Not Found')
    active=m.identity(env)
    with p.database() as db:
        if not lesson_grants.may_edit(active,db):return p.response(start,'Доступ закрыт','403 Forbidden')
        cohorts=list(db.execute('SELECT code FROM cohorts ORDER BY year,track,code'))
        modules=[('python',db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0])]
        modules+=list(db.execute('SELECT id,title FROM extra_courses ORDER BY rowid'))
        methods=env.get('REQUEST_METHOD')
        data={k:v[-1] for k,v in parse_qs(env.get('QUERY_STRING',''),keep_blank_values=True).items()}
        if methods=='POST':
            if not community.allowed_origin(env):return p.response(start,'','403 Forbidden')
            try:
                size=int(env.get('CONTENT_LENGTH','0'))
                if not 0<size<8192:raise ValueError
                data={k:v[-1] for k,v in parse_qs(env['wsgi.input'].read(size).decode(),keep_blank_values=True).items()}
                course=data.get('course')
                if course not in {x[0] for x in modules}:raise ValueError('Выберите модуль.')
                db.execute('BEGIN IMMEDIATE')
                action=data.get('action')
                if action=='integrity':
                    if data.get('enabled','0') not in ('0','1'):raise ValueError
                    db.execute('CREATE TABLE IF NOT EXISTS module_integrity(course TEXT PRIMARY KEY, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)))')
                    db.execute('INSERT INTO module_integrity VALUES(?,?) ON CONFLICT(course) DO UPDATE SET enabled=excluded.enabled',(course,int(data.get('enabled','0'))))
                    import time,json
                    db.execute('INSERT INTO command_audit(actor,action,target,created) VALUES(?,?,?,?)',(active['login'],'module_integrity',json.dumps(dict(course=course,enabled=data.get('enabled')=='1')),int(time.time())))
                elif action in ('module_unlock','module_auto'):
                    group=data.get('cohort')
                    lesson_grants.change(db,active,None,dict(data),group)
                else:raise ValueError
                location=PATH+'?'+urlencode(dict(course=course,cohort=data.get('cohort',''),saved='1'))
            except (ValueError,TypeError,KeyError,PermissionError):
                return p.response(start,'Не удалось применить настройки. Проверьте модуль и группу.','400 Bad Request')
        elif methods!='GET':
            return p.response(start,'','405 Method Not Allowed')
        if methods=='POST':return p.redirect(start,location)
        course=data.get('course','python')
        if course not in {x[0] for x in modules}:course='python'
        group=data.get('cohort',cohorts[0][0] if cohorts else '')
        if group not in {x[0] for x in cohorts}:group=cohorts[0][0] if cohorts else ''
        flag=enabled(db,course)
        published=lesson_grants.published(db,None,group)
        selected=course if course in published else next(iter(published),'')
        opened=bool(selected and db.execute('SELECT 1 FROM cohort_module_unlocks WHERE cohort=? AND course=?',(group,selected)).fetchone())
    opts=lambda rows,value:''.join('<option value="'+esc(str(k),quote=True)+'"'+(' selected' if k==value else '')+'>'+esc(str(v))+'</option>' for k,v in rows)
    notice='<p role="status" class="module-policy-notice">Настройки сохранены.</p>' if data.get('saved')=='1' else ''
    context=m.ADMIN_CONTEXT.set(active)
    try:navbar=m.navbar()
    finally:m.ADMIN_CONTEXT.reset(context)
    out=navbar+'''<style>.module-policies{max-width:1100px!important}.module-policies form{display:grid;gap:16px}.module-policies label{display:grid;gap:7px}.module-policies select,.module-policies button{max-width:100%;min-height:44px}.module-policies .policy-actions{display:flex;gap:12px;flex-wrap:wrap}.module-policies .policy-check{display:flex;align-items:center;gap:12px}.module-policies .policy-check input{width:22px;height:22px;flex:none}.module-policies .profile-card{margin:18px 0;overflow-wrap:anywhere}@media(max-width:600px){.module-policies .policy-actions>*{width:100%}}</style><main class="catalog module-policies"><a href="/admin/students">← Управление студентами</a><h1>Доступ и проверки модулей</h1>'''+notice
    out+='<section class="profile-card"><h2>Открыть модуль группе</h2><form method="get"><label>Группа<select name="cohort" onchange="this.form.submit()">'+opts([(x[0],x[0]) for x in cohorts],group)+'</select></label><noscript><button>Выбрать группу</button></noscript></form>'
    if any(k!='python' for k in published):
        out+='<form method="post"><input type="hidden" name="cohort" value="'+esc(group,quote=True)+'"><label>Модуль<select name="course">'+opts([(k,v[0]) for k,v in published.items() if k!='python'],selected)+'</select></label><p>Открытие снимает требование завершить предыдущий модуль для всей группы, включая будущие регистрации. Уроки проходятся последовательно. Личные ограничения студентов сохраняются.</p><div class="policy-actions"><button name="action" value="module_unlock">Открыть модуль всей группе</button><button name="action" value="module_auto" class="secondary">Вернуть последовательное открытие</button></div></form>'
    else:out+='<p>У группы нет дополнительных опубликованных модулей. Первый модуль доступен без открытия предыдущих.</p>'
    out+='</section><section class="profile-card"><h2>Проверка на списывание</h2><form method="get"><label>Модуль<select name="course" onchange="this.form.submit()">'+opts(modules,course)+'</select></label><input type="hidden" name="cohort" value="'+esc(group,quote=True)+'"><noscript><button>Выбрать модуль</button></noscript></form><form method="post"><input type="hidden" name="course" value="'+esc(course,quote=True)+'"><input type="hidden" name="cohort" value="'+esc(group,quote=True)+'"><input type="hidden" name="action" value="integrity"><label class="policy-check"><input type="checkbox" name="enabled" value="1"'+(' checked' if flag else '')+'>Автоматическая проверка на списывание</label><p>Контроль минимального времени практики и ухода из окна итогового тестирования. Настройка действует на всех студентов этого модуля. Правильность ответов и заполнение заданий проверяются всегда.</p><button>Сохранить проверку</button></form></section></main>'
    return p.response(start,p.page('Доступ и проверки модулей',out))

def link(group=''):
    return '<a class="button" href="'+PATH+('?'+urlencode(dict(cohort=group)) if group else '')+'">Открыть модуль группе и настроить проверки</a>'
