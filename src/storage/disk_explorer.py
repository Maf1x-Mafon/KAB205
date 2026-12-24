from pathlib import Path
from functools import lru_cache
import ui_art
"""Compact authenticated file browser over the existing module library."""
import html
import json
import mimetypes
from datetime import datetime
from urllib.parse import parse_qs,quote
import portal as p
import disk_portal as disk

def reply(start,value,status='200 OK'):
    return p.response(start,json.dumps(value,ensure_ascii=False),status,content_type='application/json')

def safe_path(relative):
    root=disk.ROOT.resolve()
    value=Path(relative)
    if value.is_absolute():raise ValueError('Недопустимый путь.')
    path=root
    for part in value.parts:
        if part in ('.','..') or part.startswith('.') or any(ord(c)<32 for c in part) or chr(92) in part:
            raise ValueError('Недопустимый путь.')
        path=path/part
        if path.is_symlink():raise ValueError('Символические ссылки защищены.')
    path=path.resolve()
    if not path.is_relative_to(root):raise ValueError('Недопустимый путь.')
    return path

@lru_cache(maxsize=32)
def linked_names(source,modified):
    import module_media
    return frozenset(module_media.prepared(Path(source))[1])

def protected(path):
    rel=path.relative_to(disk.ROOT.resolve())
    if not rel.parts or path.name=='Название модуля.txt':return True
    with p.database() as db:ids={'python'}|{r[0] for r in db.execute('SELECT id FROM extra_courses')}
    if rel.parts[0] not in ids:return False
    if len(rel.parts)==1:return True
    source=p.MODULE_PATH if rel.parts[0]=='python' else p.ROOT/'private/courses'/(rel.parts[0]+'.html')
    if len(rel.parts)==2:
        if path.name.startswith('Yandex_Practicum_'):return True
        if source.is_file():
            import module_media
            if path.name in linked_names(str(source),source.stat().st_mtime_ns):return True
    return False

def operations(env,start,session):
    if env.get('PATH_INFO') not in ('/rename','/move','/delete-folder'):return None
    import community
    if env['REQUEST_METHOD']!='POST' or session['kind']!='staff' or not community.allowed_origin(env):
        return reply(start,{'error':'Доступ запрещён.'},'403 Forbidden')
    try:
        data=community.data(env,4096);source=safe_path(data.get('file',''))
        if not source.exists():raise ValueError('Объект не найден.')
        if protected(source):return reply(start,{'error':'Этот объект используется системой или учебным модулем.'},'403 Forbidden')
        action=env['PATH_INFO']
        if action=='/delete-folder':
            if not source.is_dir():raise ValueError('Выберите папку.')
            source.rmdir()
        else:
            if action=='/rename':
                name=data.get('name','').strip()
                if not name or len(name)>200 or any(c in name for c in '/\\') or name.startswith('.'):raise ValueError('Проверьте имя.')
                destination=safe_path(str(source.parent.relative_to(disk.ROOT.resolve())/name))
            else:
                folder=safe_path(data.get('destination','').strip())
                if not folder.is_dir():raise ValueError('Папка назначения не найдена.')
                destination=folder/source.name
            if destination==source or destination.is_relative_to(source):raise ValueError('Выберите другое расположение.')
            if destination.exists():return reply(start,{'error':'Это имя уже занято.'},'409 Conflict')
            source.rename(destination)
        return reply(start,{'ok':True})
    except (ValueError,TypeError,OSError) as error:return reply(start,{'error':str(error) if isinstance(error,ValueError) else 'Не удалось выполнить действие. Папка должна быть пустой.'},'400 Bad Request')

def mutate(env,start,session,target):
    handled=operations(env,start,session)
    if handled is not None:return handled
    if env.get('PATH_INFO')!='/mkdir':return None
    import community
    if env['REQUEST_METHOD']!='POST' or session['kind']!='staff' or not community.allowed_origin(env):return reply(start,{'error':'Доступ запрещён.'},'403 Forbidden')
    try:
        d=community.data(env,4096);name=d.get('name','').strip()
        if not name or len(name)>100 or name.startswith('.') or any(c in name for c in '/\\\x00') or name in ('.','..'):raise ValueError('Проверьте название папки.')
        (target/name).mkdir()
        return reply(start,{'ok':True})
    except FileExistsError:return reply(start,{'error':'Папка уже существует.'},'409 Conflict')
    except (ValueError,TypeError,OSError) as error:return reply(start,{'error':str(error) or 'Не удалось создать папку.'},'400 Bad Request')

def hidden_roots(session):
    if session['kind']=='staff':return frozenset()
    with p.database() as db:
        roots={r[0] for r in db.execute('SELECT id FROM extra_courses WHERE visible=0')}
        if not db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]:
            roots.add('python')
    return roots

def page(env,start,session,folder,target,*,hidden):
    params=parse_qs(env.get('QUERY_STRING',''))
    sort=params.get('sort',['name'])[0]
    sort=sort if sort in ('name','size','date') else 'name'
    staff=session['kind']=='staff'
    disk.sync_media()
    files=[f for f in target.iterdir() if (target!=disk.ROOT.resolve() or f.name not in hidden) and not f.is_symlink() and not f.name.startswith('.') and f.name!='Название модуля.txt']
    def title(file):
        label=file/'Название модуля.txt'
        return label.read_text() if file.is_dir() and label.is_file() else file.name
    def key(file):
        value=file.stat().st_size if sort=='size' else -file.stat().st_mtime if sort=='date' else title(file).casefold()
        return (not file.is_dir(),value)
    files.sort(key=key)
    breadcrumbs='<a href="/">Все материалы</a>'
    parts=[]
    for segment in folder.split('/'):
        if not segment:continue
        parts.append(segment);rel='/'.join(parts)
        name=title(disk.ROOT/rel)
        breadcrumbs+=' <span aria-hidden="true">/</span> <a href="/?folder='+quote(rel)+'">'+html.escape(name)+'</a>'
    heading=title(target) if folder else 'Учебные материалы'
    body='<main class="explorer">'
    parent='/'.join(folder.strip('/').split('/')[:-1]) if folder else ''
    sidebar='<aside class="explorer-sidebar">'
    if staff:
        sidebar+='<h2>Быстрый доступ</h2>'
        for kind,label in [('video','Видео'),('image','Изображения'),('file','Документы')]:
            sidebar+='<button type="button" class="kind-filter" data-kind="'+kind+'">'+ui_art.icon(kind)+label+'</button>'
    sidebar+='<h2>Учебные модули</h2>'
    for item in sorted(disk.ROOT.iterdir(),key=lambda x:x.name):
        if item.name in hidden or not item.is_dir() or item.is_symlink() or item.name.startswith('.'):continue
        rel=item.relative_to(disk.ROOT).as_posix();label=title(item)
        sidebar+='<a'+(' aria-current="page"' if folder==rel else '')+' href="/?folder='+quote(rel)+'">'+ui_art.icon('folder')+'<span>'+html.escape(label)+'</span></a>'
        if folder.startswith(rel+'/') or folder==rel:
            for child in sorted(item.iterdir(),key=lambda x:x.name):
                if child.is_dir() and not child.is_symlink() and not child.name.startswith('.'):
                    sidebar+='<a class="explorer-subfolder" href="/?folder='+quote(child.relative_to(disk.ROOT).as_posix())+'">'+ui_art.icon('folder')+html.escape(child.name)+'</a>'
    if staff and session['subject']=='portalowner':
        sidebar+='<h2>Администрирование</h2><a href="/owner/tree">'+ui_art.icon('lock')+'Файлы сайта</a><p class="system-protection-note">Системные файлы доступны только для просмотра.</p>'
    sidebar+='</aside>'
    body+='<div class="explorer-workspace">'+sidebar+'<section class="explorer-content"><div class="explorer-pathbar"><button type="button" id="explorer-back" title="Назад" aria-label="Назад"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 12H4m7-7-7 7 7 7"/></svg></button><a href="/?folder='+quote(parent)+'" id="explorer-up" class="explorer-action" title="На уровень выше" aria-label="На уровень выше"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20V4m-7 7 7-7 7 7"/></svg></a><button type="button" id="explorer-refresh" title="Обновить" aria-label="Обновить"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 4v6h-6M21 10a9 9 0 1 0-.5 6"/></svg></button><span>'+(html.escape(heading) if folder else '')+'</span><button type="button" data-file-view="list" aria-label="Список"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 5h13M8 12h13M8 19h13M3 5h1M3 12h1M3 19h1"/></svg></button><button type="button" data-file-view="grid" aria-label="Плитки"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg></button></div>'
    body+='<div class="explorer-toolbar"><label class="explorer-search">Поиск<input id="file-search" type="search" placeholder="Найти в этой папке"></label><label>Сортировка<select id="file-sort"><option value="name">По названию</option><option value="date">Сначала новые</option><option value="size">По размеру</option></select></label>'
    if staff:body+='<button type="button" id="new-folder" class="secondary">Новая папка</button><label class="button explorer-upload">Загрузить<input type="file" id="explorer-upload" multiple></label>'
    body+='</div><p id="explorer-status" role="status"></p><div class="explorer-table"><table><thead><tr><th>Название</th><th>Изменён</th><th>Размер</th><th><span class="sr-only">Действия</span></th></tr></thead><tbody>'
    for file in files:
        rel=file.relative_to(disk.ROOT).as_posix()
        directory=file.is_dir();name=title(file);ext=file.suffix.upper().lstrip('.')[:5]
        href='/?folder='+quote(rel) if directory else '/file/'+quote(rel)
        size=file.stat().st_size
        size_text='—' if directory else f'{size/2**30:.1f} ГБ' if size>=2**30 else f'{size/2**20:.1f} МБ' if size>=2**20 else f'{size/1024:.0f} КБ'
        icon=ui_art.icon('folder' if directory else 'video' if file.suffix.lower() in ('.mp4','.webm') else 'image' if file.suffix.lower() in ('.png','.jpg','.webp','.jpeg') else 'file','file-thumbnail')
        kind='video' if file.suffix.lower() in ('.mp4','.webm') else 'image' if file.suffix.lower() in ('.png','.jpg','.jpeg','.gif','.webp','.svg') else ''
        preview_kind=kind or ('text' if file.suffix.lower() in ('.txt','.md','.json','.csv','.py','.html','.css','.js') and file.stat().st_size<=1048576 else '')
        preview=' data-preview="'+preview_kind+'"' if preview_kind else ''
        name_attr=html.escape(name,quote=True)
        locked=protected(file)
        body+='<tr tabindex="0" data-rel="'+html.escape(rel,quote=True)+'" data-label="'+name_attr+'" data-size="'+size_text+'" data-kind="'+('folder' if directory else kind or 'file')+'" data-locked="'+str(locked).lower()+'" data-name="'+name_attr.casefold()+'"><td><a class="explorer-entry" href="'+href+'"'+preview+'>'+icon+'<span>'+html.escape(name)+'</span></a></td><td class="file-date">'+datetime.fromtimestamp(file.stat().st_mtime).strftime('%d.%m.%Y %H:%M')+'</td><td>'+size_text+'</td><td>'
        if not directory:body+='<a class="explorer-action" href="'+href+'?download=1" download>Скачать</a>'
        if staff and not directory and not locked:body+='<button type="button" class="explorer-action delete-file" data-file="'+html.escape(rel,quote=True)+'" data-label="'+name_attr+'">Удалить</button>'
        if locked:body+='<span class="protected-badge" title="Используется учебным модулем">'+ui_art.icon('lock')+'</span>'
        elif staff:
            body+='<button type="button" class="explorer-action rename-entry">Переименовать</button><button type="button" class="explorer-action move-entry">Переместить</button>'
            if directory:body+='<button type="button" class="explorer-action remove-folder">Удалить</button>'
        body+='</td></tr>'
    body+='</tbody></table><p id="explorer-empty"'+(' hidden' if files else '')+'>В папке пока нет файлов.</p></div><p class="explorer-count">'+str(len(files))+' объектов</p></section><aside class="explorer-inspector"><div id="selection-icon"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 7V4h8l3 3h9v13H2z"/></svg></div><h2 id="selection-title">Сведения</h2><p id="selection-details">Выберите файл или папку.</p><button id="selection-open" type="button" hidden>Открыть</button><button id="selection-copy" class="secondary" type="button" hidden>Копировать ссылку</button><p class="system-protection-note"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="10" width="14" height="12" rx="2"/><path d="M8 10V6a4 4 0 0 1 8 0v4"/></svg> Служебные папки и связанные с уроками файлы защищены.</p></aside></div><dialog id="file-preview"><header><h2 id="preview-title"></h2><button type="button" id="preview-close" aria-label="Закрыть просмотр">×</button></header><div id="preview-content"></div></dialog></main>'
    return p.response(start,p.page('Материалы',body+(p.ROOT/'explorer-ui.html').read_text()+(p.ROOT/'explorer-pro.html').read_text(),staff_appearance=session['kind']=='staff'),headers=[('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")])
