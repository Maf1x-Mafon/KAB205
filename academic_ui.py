from academic import (h,p,role,GROUP_MANAGERS,PLAN_MANAGERS,options,subjects,create_group,assign,refresh,assignments,
                      mapping,move,period,fields,parse_qs,sqlite3,quote,re,csv,io)
import roster_import

def route(env,start,active):
    path=env['PATH_INFO']
    if path not in ('/admin/academics','/admin/my-password'):return None
    if not active:return p.redirect(start,'/login')
    method=env['REQUEST_METHOD']
    if method not in ('GET','POST') or method=='POST' and env.get('HTTP_ORIGIN')!=p.ORIGIN:
        return p.response(start,'Доступ запрещён','403 Forbidden')
    if path=='/admin/my-password':return p.response(start,'Доступ запрещён','403 Forbidden')
    staff_role=role(active)
    if staff_role not in GROUP_MANAGERS:return p.response(start,'Доступ запрещён','403 Forbidden')
    edit_plan=staff_role in PLAN_MANAGERS
    params=parse_qs(env.get('QUERY_STRING',''))
    selected=params.get('g',[''])[0]
    if method=='GET' and ('template' in params or 'csv' in params):
        if 'template' in params:
            rows=[['Фамилия','Имя','Отчество'],['Иванов','Иван','Иванович']]
        else:
            with p.database() as db:
                rows=[['Группа','Направление','Курс','ФИО','Почта']]+db.execute("""SELECT r.group_code,c.track,c.year,r.name,a.email
                FROM roster r JOIN cohorts c ON c.code=r.group_code LEFT JOIN accounts a ON a.roster_id=r.id
                WHERE r.group_code=? ORDER BY r.name""",(selected,)).fetchall()
        f=io.StringIO(newline='')
        w=csv.writer(f,delimiter=';')
        for row in rows:
            w.writerow(["'"+str(v) if str(v).lstrip().startswith(('+','-','=','@')) else v for v in row])
        if 'xlsx' in params:
            import class_exports
            return class_exports.excel(start,f.getvalue(),'group')
        return p.response(start,f.getvalue().encode('utf-8-sig'),content_type='text/csv; charset=utf-8',headers=[('Content-Disposition','attachment; filename="group.csv"')])
    note='Изменения сохранены.' if 'saved' in params else ''
    added=params.get('added',[''])[0]
    if added.isdecimal():note='Добавлено студентов — '+added[:4]+'. Повторные записи пропущены.'
    if method=='POST':
        try:
            d=fields(env,3_000_000)
            op=d.get('op')
            if not edit_plan and op not in ('create','preview','import','move'):
                return p.response(start,'Доступ запрещён','403 Forbidden')
            selected=d.get('group','').strip().upper()
            if op in ('preview','import'):
                if selected not in p.GROUPS:raise ValueError('Выберите группу.')
                batch,duplicates=roster_import.parse(d.get('file',''))
                if op=='preview':
                    with p.database() as db:existing={r[0] for r in db.execute('SELECT search_name FROM roster WHERE group_code=?',(selected,))}
                    names=[v for k,v in batch.items() if k not in existing]
                    import community
                    return community.reply(start,{'names':names[:40],'count':len(names),'skip':len(batch)+duplicates-len(names)})
            with p.database() as db:
                db.execute('BEGIN IMMEDIATE')
                if op=='subject':
                    track=d.get('track','').upper().strip()
                    code=' '.join(d.get('code','').upper().split())
                    title=' '.join(d.get('title','').split())
                    if not re.fullmatch('[А-ЯЁA-Z0-9-]{1,20}',track) or not code or len(code)>40 or not title or len(title)>240 or d.get('year') not in ('1','2','3'):
                        raise ValueError('Проверьте направление, курс и дисциплину.')
                    db.execute('INSERT INTO subjects(track,year,code,title) VALUES(?,?,?,?)',(track,int(d['year']),code,title))
                elif op=='create':
                    create_group(db,selected,d['track'],int(d['year']))
                elif op=='move':
                    move(db,int(d['student']),d['dst'],active['login'],selected)
                    selected=d['dst']
                elif op=='assign':
                    mid=d['module']
                    if mid!='python' and not db.execute('SELECT 1 FROM extra_courses WHERE id=?',(mid,)).fetchone():
                        raise ValueError('Модуль недоступен.')
                    assign(db,mid,int(d['subject']))
                elif op=='import':
                    added=roster_import.add(db,selected,batch)
                else:raise ValueError('Неизвестное действие.')
            if op=='create':refresh()
            return p.redirect(start,path+'?saved=1&g='+quote(selected)+('&added='+str(added) if op=='import' else ''))
        except sqlite3.IntegrityError:note='Такая группа, дисциплина или студент уже есть. Изменения отменены.'
        except (ValueError,KeyError,OverflowError) as exc:note=str(exc) if type(exc)==ValueError and re.match('[А-ЯЁ]',str(exc)) else 'Не удалось прочитать данные формы.'
        if locals().get('op')=='preview':
            import community
            return community.reply(start,{'error':note},'400 Bad Request')
        return render(start,selected,note,'400 Bad Request',edit_plan=edit_plan)
    return render(start,selected,note,edit_plan=edit_plan)

def render(start,selected,note,status='200 OK',*,edit_plan=False):
    import management as m,admin_settings,lesson_grants
    with p.database() as db:
        groups=assignments(db)
        if selected not in groups:selected=next(iter(groups))
        can_password=admin_settings.can_set_student_password(m.ADMIN_CONTEXT.get(),db,selected)
        roster=db.execute('SELECT r.id,r.name,a.id account_id FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id WHERE r.group_code=? ORDER BY r.name,r.id',(selected,)).fetchall()
        people=[(r["id"],r["name"]) for r in roster]
        counts=dict(db.execute('SELECT group_code,count(*) FROM roster GROUP BY group_code'))
        sub=subjects(db)
        tracks=[(r[0],r[0]) for r in db.execute('SELECT DISTINCT track FROM subjects ORDER BY track')]
        mods=[('python',db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0])]+[tuple(r) for r in db.execute('SELECT id,title FROM extra_courses ORDER BY rowid')]
        bound=mapping(db)
    g=groups[selected]
    parallel=[(k,k) for k,v in groups.items() if k!=selected and (v['year'],v['track'])==(g['year'],g['track'])]
    menu=''.join(f'<a href="?g={quote(k)}" {"aria-current=page" if k==selected else ""}><strong>{k}</strong><span>{v["track"]} · {v["year"]} курс</span><b>{counts.get(k,0)}</b></a>' for k,v in groups.items())
    year='<label>Курс<select name="year">'+options([(k,str(k)+' курс') for k in (1,2,3)],g['year'])+'</select></label>'
    body=m.navbar()+lesson_grants.ACTION_STYLE+f'''<main class="catalog acad"><a href="/admin">← Управление</a>
    <h1>Направления и группы</h1><p>Автоперевод 1 августа {period()+1} года по Москве. После 3 курса группа остаётся на 3 курсе.</p>
    <p role="status">{h(note)}</p>
    <div class="acad-grid"><section><h2>Группы</h2><nav class="cohort-list">{menu}</nav>
    <details><summary>＋ Создать группу</summary><form method="post">
    <input type="hidden" name="op" value="create"><label>Код группы<input required name="group" maxlength="24" placeholder="25ИС2-8"></label>
    <label>Направление<select name="track">{options(tracks,g["track"])}</select></label>{year}<button>Создать</button></form></details>
    '''
    if edit_plan:
        body+=f'''<details><summary>＋ Направление или дисциплина</summary>
    <form method="post"><input type="hidden" name="op" value="subject">
    <label>Код направления<input name="track" maxlength="20" required list="study-tracks" placeholder="ИС"></label>
    <datalist id="study-tracks">{options(tracks)}</datalist>{year}
    <label>Код дисциплины<input name="code" maxlength="40" placeholder="ОП.02" required></label>
    <label>Название<input name="title" maxlength="240" required></label><button>Добавить</button></form></details>'''
    body+=f'''</section>
    <section><p class="eyebrow">{g['track']} · {g['year']} курс</p><h2>{selected} · {len(people)} чел.</h2>
    <div class="acad-actions"><a class="button" href="/admin/groups/{quote(selected)}">Сводка группы</a>
    <a class="button" href="/admin/students?group={quote(selected)}">Управление учениками</a>
    <a class="acad-export" href="?csv=1&amp;g={quote(selected)}" aria-label="Скачать список группы в CSV">CSV</a><a class="acad-export" href="?csv=1&amp;xlsx=1&amp;g={quote(selected)}" aria-label="Скачать список группы в Excel">Excel</a></div>
    <details open><summary>Импорт из Excel и CSV</summary><p>Первый лист XLSX или CSV до 1,5 МБ. Колонка «ФИО» или отдельные фамилия и имя. Одинаковые записи в группе пропускаются.</p>
    <a href="?template=1">Скачать образец CSV</a><form method="post" id="group-import">
    <input type="hidden" name="group" value="{selected}"><input type="hidden" name="op" value="import"><input type="hidden" name="file">
    <label>Список студентов<input type="file" id="acad-file" required accept=".xlsx,.csv"></label>
    <output id="acad-preview"></output><button disabled>Добавить в {selected}</button></form></details>'''
    if parallel and people:
        body+=f'''<details><summary>Перевод в параллель</summary><p>Учётная запись, работы и прогресс сохранятся.</p>
        <form method="post"><input type="hidden" name="op" value="move"><input type="hidden" name="group" value="{selected}">
        <label>Студент<select name="student" required><option value="">Выберите студента</option>{options(people)}</select></label>
        <label>Новая группа<select name="dst">{options(parallel)}</select></label><button>Перевести</button></form></details>'''
    else:body+='<p>Для перевода нужны студенты в этой группе и вторая группа того же направления и курса.</p>'
    body+='<details><summary>Состав группы</summary><ol class="acad-people">'
    for r in roster:
        body+=f'<li><span>{h(r["name"])}</span> <a href="/admin/student-settings/{r["id"]}">Доступ</a> '+admin_settings.password_link(r['id'],r['account_id'],can_password)+('' if r['account_id'] else ' · После регистрации')+'</li>'
    body+='</ol></details></section></div>'
    body+='<section><h2>Учебный план</h2><p>Модуль доступен только на выбранном направлении и курсе. Видимость для студентов задаётся в настройках модуля.</p><ul>'+''.join('<li>'+h(label)+'</li>' for _,label in sub)+'</ul>'
    for mid,title in mods:
        if not edit_plan:
            subject=bound.get(mid)
            if subject and (subject['track'],subject['year'])==(g['track'],g['year']):
                body+=f'<p><strong>{h(title)}</strong> · {h(subject["code"])}</p>'
            continue
        body+=f'''<form method="post" class="binding"><input type="hidden" name="op" value="assign"><input type="hidden" name="module" value="{mid}"><input type="hidden" name="group" value="{selected}">
        <strong>{h(title)}</strong><select name="subject" aria-label="Дисциплина модуля {h(title)}">{options([(v,t.split(" — ")[0]) for v,t in sub],bound.get(mid,{}).get('id'))}</select><button>Сохранить</button></form>'''
    return p.response(start,p.page('Направления и группы',body+'''</section></main>
<style>
.acad-people{padding-inline-start:20px}.acad-people li{margin-block:14px}.acad-people li span{display:block;font-weight:600}.acad-people li a{display:inline-flex;align-items:center;min-height:44px;margin-right:8px;white-space:normal;max-width:100%;font-size:15px}.acad{overflow-wrap:anywhere}.acad h1{font-size:clamp(1.7rem,4vw,3rem)}.acad h2{margin:0 0 12px}.acad [role=status]{font-weight:bold;color:var(--accent,#bc6e13)}
.acad-grid{display:grid;grid-template-columns:minmax(260px,1fr) minmax(0,2fr);gap:20px;margin-block:20px}
.acad section{min-width:0;border:1px solid #95897461;border-radius:20px;padding:clamp(14px,2vw,26px);background:#99896608}
.acad details,.acad .binding{border-top:1px solid #93877152;margin-top:16px;padding-top:16px}
.acad summary{cursor:pointer;color:inherit;font-weight:700;line-height:1.55}.acad form,.acad label,.cohort-list{display:grid;gap:12px;min-width:0}
.acad form{margin-top:16px}.acad select,.acad input,.acad .custom-select,.acad form>*{min-width:0;max-width:100%;width:100%;box-sizing:border-box}
.acad .binding{grid-template-columns:minmax(0,1fr) minmax(0,1.35fr) auto;align-items:center}
.cohort-list a{display:grid;gap:6px;grid-template-columns:1fr 1fr auto;align-items:center;padding:12px;border:1px solid #95897455;border-radius:12px;text-decoration:none;color:inherit}
.cohort-list a[aria-current],.cohort-list a:hover{background:#ffad2524;border-color:#d99426}
.acad-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.acad-actions a{display:inline-flex;min-height:46px;align-items:center;justify-content:center;box-sizing:border-box;margin:0!important}
.acad-actions a.acad-export{border:1px solid #95897485;border-radius:12px;padding:0 16px;color:inherit;text-decoration:none;font-weight:650}
.acad-actions a.acad-export:is(:hover,:focus-visible){border-color:#d99426;background:#ffad2524}
html[data-theme] .acad details>summary{color:inherit;min-height:40px}
.acad details>form{margin-bottom:16px}
@media(max-width:610px){.acad-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.acad-actions a.button{grid-column:1/-1;white-space:normal!important;text-align:center}}
.acad output{white-space:pre-line;max-height:12rem;overflow:auto}
.acad .binding button{white-space:nowrap}html[data-theme] body .acad .portal-select-trigger,html[data-theme] body .acad .portal-select-option{height:auto!important;min-height:44px;white-space:normal!important;text-align:left;overflow-wrap:anywhere;line-height:1.35!important}
.acad .portal-select{min-width:0;max-width:100%}.acad .portal-select-trigger>*{white-space:normal!important;min-width:0}
@media(max-width:850px){.acad-grid,.acad .binding{grid-template-columns:minmax(0,1fr)}.acad .cohort-list{max-height:225px;overflow:auto}}
</style><script>
(()=>{let f=document.getElementById('group-import'),input=f.querySelector('#acad-file'),out=f.querySelector('output'),submit=f.querySelector('button'),rev=0;
input.onchange=async()=>{const r=++rev;submit.disabled=true;f.elements.file.value='';out.textContent='';if(!input.files[0])return;
try{const blob=input.files[0];if(blob.size>1500000)throw Error('Максимальный размер — 1,5 МБ.');
const data=await new Promise((ok,no)=>{const a=new FileReader();a.onload=()=>ok(a.result.split(',')[1]);a.onerror=no;a.readAsDataURL(blob)});
if(r!==rev)return;out.textContent='Проверяем список…';
const resp=await fetch(location.pathname,{method:'POST',body:new URLSearchParams({op:'preview',file:data,group:f.elements.group.value})}),v=await resp.json();
if(r!==rev)return;if(!resp.ok)throw Error(v.error);
f.elements.file.value=data;out.textContent='К добавлению — '+v.count+' · Уже есть или повторяются — '+v.skip+'\\n'+v.names.join('\\n')+(v.count>40?'\\n…':'');submit.disabled=!v.count;
}catch(e){if(r===rev)out.textContent=e.message||'Не удалось открыть список.'}}})();
</script>'''),status)
