"""Explicit previews and one-use confirmation for staff system commands."""
import json
import secrets
import time
import portal as p
import community
import admin_settings
import communications
import management
import academic

def setup():
    with p.database() as db:
        db.executescript('CREATE TABLE IF NOT EXISTS command_previews(token TEXT PRIMARY KEY,actor TEXT NOT NULL,payload TEXT NOT NULL,expires INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS command_audit(id INTEGER PRIMARY KEY,actor TEXT NOT NULL,action TEXT NOT NULL,target TEXT NOT NULL,created INTEGER NOT NULL);')

def route(env,start,who):
    path=env.get('PATH_INFO','')
    if not path.startswith('/messenger/commands'):return None
    if not who or who[0]!='staff':return community.reply(start,{'error':'Доступ запрещён.'},'403 Forbidden')
    actor=who[1]
    if env['REQUEST_METHOD']=='GET' and path=='/messenger/commands':
        with p.database() as db:
            curriculum={group:sorted(keys) for group,keys in academic.curriculum(db).items()}
            people=[dict(r) for r in db.execute('SELECT r.id,r.name,r.group_code,a.id account_id FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id ORDER BY r.group_code,r.name')]
            modules=[{'id':'python','title':db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0],'lessons':management.total()}]+[dict(r) for r in db.execute('SELECT id,title,lessons FROM extra_courses ORDER BY rowid')]
        return community.reply(start,{'students':people,'modules':modules,'curriculum':curriculum})
    if env['REQUEST_METHOD']!='POST' or not community.allowed_origin(env):return community.reply(start,{'error':'Откройте страницу заново.'},'403 Forbidden')
    try:
        data=community.data(env)
        if path=='/messenger/commands/preview':
            action=data.get('action')
            if action in ('rollback_progress','block_student','unblock_student'):
                import advanced_commands
                return advanced_commands.preview(start,actor,data)
            if action not in ('reset_progress','delete_student'):raise ValueError('Выберите команду.')
            roster=int(data.get('roster',0));course=data.get('course','all')
            with p.database() as db:
                row=db.execute('SELECT r.id,r.name,r.group_code,a.id account FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id WHERE r.id=?',(roster,)).fetchone()
                if not row:raise ValueError('Ученик не найден.')
                if action=='reset_progress' and not row['account']:raise ValueError('У ученика ещё нет аккаунта.')
                payload={'action':action,'roster':roster,'account':row['account'],'name':row['name'],'group':row['group_code'],'course':course}
                if action=='reset_progress':
                    scope=sorted(academic.account_modules(db,row['account']))
                    if not scope or (course!='all' and course not in scope):raise ValueError('Выберите модуль учебного плана студента.')
                    if course=='all':payload['scope']=scope
                if action=='delete_student':summary='Удалить ученика '+row['name']+' из группы '+row['group_code']+'? Аккаунт, ответы и прогресс будут удалены.'
                else:summary='Сбросить прогресс '+row['name']+' ('+row['group_code']+') '+('по всем модулям' if course=='all' else 'по выбранному модулю')+'? Студент получит системное уведомление.'
                token=secrets.token_urlsafe(32)
                db.execute('DELETE FROM command_previews WHERE expires<=?',(time.time(),))
                db.execute('INSERT INTO command_previews VALUES(?,?,?,?)',(p.digest(token),actor,json.dumps(payload),int(time.time())+120))
            return community.reply(start,{'token':token,'summary':summary})
        if path=='/messenger/commands/execute':
            if data.get('confirm') is not True:raise ValueError('Подтвердите выполнение команды.')
            token=data.get('token','')
            if not isinstance(token,str):raise ValueError('Обновите подтверждение.')
            with p.database() as db:
                db.execute('BEGIN IMMEDIATE')
                preview=db.execute('SELECT payload FROM command_previews WHERE token=? AND actor=? AND expires>?',(p.digest(token),actor,time.time())).fetchone()
                if not preview:raise ValueError('Подтверждение истекло или уже использовано.')
                item=json.loads(preview['payload'])
                current=db.execute('SELECT r.name,r.group_code,a.id account FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id WHERE r.id=?',(item['roster'],)).fetchone()
                if not current or current['account']!=item['account'] or current['name']!=item['name'] or current['group_code']!=item['group']:raise ValueError('Данные ученика изменились. Выберите его заново.')
                if item['action']=='reset_progress':
                    scope=sorted(academic.account_modules(db,item['account']))
                    if (item['course']=='all' and (not scope or item.get('scope')!=scope)) or (item['course']!='all' and item['course'] not in scope):
                        raise ValueError('Учебный план изменился. Выберите модуль заново.')
                    courses=scope if item['course']=='all' else [item['course']]
                    for course in courses:admin_settings.reset_work(db,item['account'],course)
                    communications.add_notice(db,item['account'],{'login':actor},'Сброс прогресса','Ваш учебный прогресс сброшен '+('по всем модулям.' if item['course']=='all' else 'по выбранному модулю.'),send_as='system')
                    result='Прогресс ученика '+item['name']+' ('+item['group']+') сброшен.'
                elif item['action'] in ('rollback_progress','block_student','unblock_student'):
                    import advanced_commands
                    result=advanced_commands.execute(db,item,actor)
                else:
                    management.delete_student(db,item['roster'])
                    result='Ученик '+item['name']+' ('+item['group']+') удалён.'
                db.execute('DELETE FROM command_previews WHERE token=?',(p.digest(token),))
                db.execute('INSERT INTO command_audit(actor,action,target,created) VALUES(?,?,?,?)',(actor,item['action'],json.dumps(item,ensure_ascii=False),int(time.time())))
                db.execute('INSERT INTO channel_messages(room,sender,body,created,nonce) VALUES(?,?,?,?,?)',('server:'+actor,'__system__',result+' Исполнитель: '+community.me(who)['name'],int(time.time()),secrets.token_urlsafe(16)))
            return community.reply(start,{'ok':True,'message':result})
        raise ValueError('Команда не найдена.')
    except (ValueError,TypeError,KeyError) as error:return community.reply(start,{'error':str(error) or 'Проверьте данные.'},'400 Bad Request')
