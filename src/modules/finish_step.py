"""A validated last lesson is checkpointed separately from certification."""
import html
import json
import secrets
import time
import portal as p
import lesson_grants

KEY='__final_checkpoint'

def ready(work,account,course,total,revision):
    if not work or work.get('completed')!=total-1:
        return None
    item=work.get(KEY)
    if not isinstance(item,dict) or item.get('scope')!=[account,course,total,revision]:
        return None
    return item.get('token')

def pending_card(db,account,course,total,done):
    if done!=total-1:return False
    import admin_settings
    if course=='python':
        row=db.execute('SELECT payload FROM student_work WHERE account_id=?',(account,)).fetchone()
    else:
        row=db.execute('SELECT payload FROM extra_work WHERE course=? AND account=?',(course,account)).fetchone()
    return bool(row and ready(json.loads(row[0]),account,course,total,admin_settings.revision(db,account,course))
                and lesson_grants.available(lesson_grants.state(db,account,course),done,done))

def advance(start):
    return p.response(start,'{"pendingFinal":true}',content_type='application/json',
                      headers=[('X-Final-Ready','1')])

def stage(db,start,account,course,total,revision,work,now):
    # Called only after all the normal evidence, time and access checks.
    work['completed']=total-1
    work[KEY]={'scope':[account,course,total,revision],'token':secrets.token_hex(24)}
    store(db,account,course,work,now)
    return advance(start)

def store(db,account,course,work,now):
    payload=json.dumps(work,ensure_ascii=False)
    if course=='python':
        db.execute('INSERT INTO student_work VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated',(account,payload,now))
    else:
        db.execute('INSERT INTO extra_work VALUES(?,?,?,?,?) ON CONFLICT(course,account) DO UPDATE SET payload=excluded.payload,completed=excluded.completed,updated=excluded.updated',(course,account,payload,work['completed'],now))
    return payload

def guard(db,start,account,course,total,revision,prev,work,policy,data):
    # Caller holds BEGIN IMMEDIATE. Never accept a replacement payload from
    # another tab or a client-supplied checkpoint as proof of completion.
    token=ready(work,account,course,total,revision) if prev==total-1 else None
    if 'confirm_finish' not in data:
        if token:return advance(start)
        if data['completed']<prev:
            return p.response(start,'Обновите урок. Прогресс уже изменился.','409 Conflict')
        return None
    if not token or data['confirm_finish']!=token or data['completed']!=total:
        return p.response(start,'Обновите страницу завершения.','409 Conflict')
    if not lesson_grants.available(policy,total-1,prev):
        return p.response(start,'Доступ к уроку изменился.','409 Conflict')
    import academic
    if course not in academic.account_modules(db,account):
        return p.response(start,'Модуль недоступен.','403 Forbidden')
    if course!='python':
        import courses
        if courses.prerequisite_in(db,account,course) or not db.execute('SELECT 1 FROM extra_courses WHERE id=? AND visible=1 AND lessons=?',(course,total)).fetchone():
            return p.response(start,'Модуль недоступен.','403 Forbidden')
    work.pop(KEY)
    work['completed']=total
    now=int(time.time())
    saved=store(db,account,course,work,now)
    if course=='python':
        db.execute('INSERT INTO progress VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET completed=excluded.completed,updated=excluded.updated',(account,total,now))
        db.execute("INSERT INTO learning_events(account_id,lesson,kind,happened,snapshot) VALUES(?,?,'complete',?,?)",(account,total,now,saved))
    else:
        db.execute('INSERT INTO extra_events(course,account,lesson,happened,payload) VALUES(?,?,?,?,?)',(course,account,total,now,saved))
    return p.response(start,json.dumps({'completed':total,'finished':True}),content_type='application/json')

def material(start,account,course,total,revision,token,title):
    target='/progress' if course=='python' else '/modules/custom/'+course+'/state'
    data={'account_id':account,'completed':total,'__revision':revision,'confirm_finish':token}
    tips={
     'python':'Вспомните одно своё решение. Какие данные программа получает на входе, что возвращает и как поведёт себя на пустом вводе? При разборе начните с небольшого примера.',
     'b2604ac001000001':'При разборе практики объясните, что меняет каждая команда и как проверить результат. Для службы сравните запуск сейчас и автозапуск после перезагрузки.',
     'b2604ac001000003':'В Windows 11 вы работали в CMD и PowerShell. Вспомните, как вывести содержимое файла в каждой оболочке и как отличить запущенную службу от службы с автоматическим запуском.',
     'b2604ac001000002':'В Windows Server локальная учётная запись действует на одном компьютере, а доменная хранится в Active Directory. При проверке доступа важно учитывать, где создан пользователь и в какие группы он входит.',
     'b2604ac001000004':'Вы выполнили задания в Linux, Windows 11 и Windows Server. Ответы и журнал команд сохранены. Время тестирования остановлено.',
     '40736f1e08b8f81c':'При проверке ответа модели разделите факты и предположения. Вспомните, какие уточнения в запросе помогли получить более точный результат.',
     'ffb7a34b1b2c4634':'Для повторного анализа проверьте путь к данным, типы столбцов и обработку пропусков. Объясните, как каждый шаг повлиял на результат.',
    }
    tip=tips.get(course,'Выберите одно задание из модуля и мысленно повторите ход решения. Сформулируйте цель, объясните выбор способа и назовите признак, по которому можно проверить результат.')
    body="""<style>
    .end-lesson{max-width:760px;margin:clamp(24px,8vh,90px) auto;padding:0 16px}
    html[data-theme=dark] .end-sheet{background:#1c2023}
    html:not([data-theme=dark]) .end-sheet{background:#fffbf4}
    .end-sheet{border:1px solid #97847055;border-radius:24px;padding:clamp(21px,5vw,48px);box-shadow:0 12px 45px #1713080a}
    .end-lesson h1{font-size:clamp(27px,5vw,44px);line-height:1.12;letter-spacing:-.03em;margin:22px 0 10px;overflow-wrap:anywhere}
    .end-lesson h2{font-size:21px;margin:24px 0 4px}
    .end-lesson p{line-height:1.56;margin:8px 0 17px}
    .end-lesson .end-count{background:#34b58619;border:1px solid #39b88d66;border-radius:12px;padding:14px 17px}
    .end-buttons{display:flex;gap:12px 24px;align-items:center;flex-wrap:wrap}
    .end-buttons button{max-width:100%;width:auto;min-height:48px;padding:12px 22px}
    .end-lesson .end-top{display:flex;align-items:center;gap:12px;font-weight:650;letter-spacing:.025em}
    .end-lesson .end-top svg{color:#e2a333;flex:none}
    @media (max-width:580px){
     .end-lesson{padding:0 12px;margin:17px auto}
     .end-lesson h1{margin-top:13px}.end-lesson h2{font-size:18px;margin-top:15px}
     .end-lesson p{font-size:15px;margin:5px 0 11px;line-height:1.4}
     .end-buttons{justify-content:center}.end-buttons button{width:100%}
    }
    </style>
    <main class="end-lesson" data-finish-lesson><section class="end-sheet">
    <div class="end-top"><svg width="32" height="32" viewBox="0 0 32 32" fill="none" aria-hidden="true"><path d="M5 29V4c7-5 13 6 22 1v15c-9 5-15-6-22-1" stroke="currentColor" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round"/></svg>Методический материал</div>
    <h1>Завершение модуля</h1><p>__TITLE__</p>
    <p class="end-count">✓ Уроки пройдены · __N__ из __N__. Работа сохранена.</p>
    <h2>Итоги</h2><p>__TIP__</p>
    <p>Этот урок без таймера и заданий. Нажмите «Завершить модуль», чтобы зафиксировать результат. Уроки и решения останутся доступны для просмотра.</p>
    <div class="end-buttons"><button type="button" id="confirm-finish">Завершить модуль</button><a href="/modules">Вернуться к модулям</a></div>
    <div role="status" aria-live="polite" id="end-status"></div></section></main>
    <script>(()=>{const btn=document.getElementById('confirm-finish'),status=document.getElementById('end-status');
    addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
    btn.onclick=async()=>{
      if(btn.disabled)return;
      btn.disabled=true;status.textContent='Сохраняем итог…';
      try{
       const r=await fetch('__TARGET__',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(__DATA__)});
       if(r.redirected||r.status===401||r.status===403||r.status===409){location.replace('/modules');return}
       if(!r.ok||!(await r.json()).finished)throw Error();
       try{const c=new BroadcastChannel('portal-module-state');c.postMessage('__COURSE__');c.close()}catch{}
       location.replace(location.pathname);
      }catch{status.textContent='Не удалось подтвердить завершение. Работа сохранена. Повторите попытку.';btn.disabled=false}
    }})();</script>"""
    body=body.replace('__TIP__',tip).replace('__N__',str(total)).replace('__TARGET__',target).replace('__COURSE__',course).replace('__DATA__',json.dumps(data)).replace('__TITLE__',html.escape(title))
    return p.response(start,p.page('Завершение модуля',body),headers=[('Cache-Control','no-store')])

