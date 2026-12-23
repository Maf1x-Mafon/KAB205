"""Read-only site workspace browser, restricted to portalowner."""
import html
import json
import mimetypes
from pathlib import Path
from urllib.parse import parse_qs,quote
import portal as p

TEXT={'.py','.js','.css','.html','.txt','.md','.json','.conf','.toml','.xml','.yaml','.yml'}
MEDIA={'.png','.jpg','.jpeg','.webp','.gif','.mp4','.webm','.pdf'}

def target(value):
    root=p.ROOT.resolve()
    path=root
    for part in Path(value).parts:
        if part in ('..','/') or '\x00' in part:raise ValueError()
        path=path/part
        if path.is_symlink():raise ValueError()
    path=path.resolve()
    if not path.is_relative_to(root):raise ValueError()
    return path

def readable(path):
    rel=path.relative_to(p.ROOT.resolve())
    if any(part.startswith('.') for part in rel.parts):return False
    if 'private' in rel.parts:
        return len(rel.parts)>2 and rel.parts[1] in ('library','courses','module-media') and path.suffix.lower() in TEXT|MEDIA
    name=path.name.lower()
    return not any(word in name for word in ('secret','password','credential','token','activate','key','sqlite','.db','backup','before-')) and path.suffix.lower() in TEXT|MEDIA

def route(env,start,who):
    if who!=('staff','portalowner'):return p.response(start,'Доступ запрещён','403 Forbidden')
    if env['REQUEST_METHOD'] not in ('GET','HEAD'):return p.response(start,'','405 Method Not Allowed')
    query=parse_qs(env.get('QUERY_STRING',''))
    try:path=target(query.get('path',[''])[0])
    except (ValueError,OSError):return p.response(start,'Недопустимый путь','403 Forbidden')
    if not path.exists():return p.response(start,'Не найдено','404 Not Found')
    mode=query.get('mode',[''])[0]
    if path.is_file():
        if not readable(path):return p.response(start,'Содержимое защищено. Доступно только имя файла.','403 Forbidden')
        if mode=='raw':
            import disk_portal
            return disk_portal.stream(env,start,path)
        if path.suffix.lower() in TEXT and path.stat().st_size<=2_000_000:
            content=path.read_text(errors='replace')
            preview='<p><a class="button secondary" href="/owner/tree?'+quote_query(path,mode='raw')+'">Скачать файл</a></p><pre class="source-preview"><code>'+html.escape(content)+'</code></pre>'
        elif path.suffix.lower() in MEDIA:
            url='/owner/tree?'+quote_query(path,mode='raw')
            preview='<video controls playsinline src="'+url+'"></video>' if path.suffix.lower() in ('.mp4','.webm') else '<img src="'+url+'" alt="Просмотр файла">' if path.suffix.lower()!='.pdf' else '<a class="button" href="'+url+'">Открыть PDF</a>'
        else:preview='<p>Файл слишком большой для текстового просмотра.</p>'
        body='<main class="owner-browser"><h1>'+html.escape(path.name)+'</h1><p><a href="/owner/tree?'+quote_query(path.parent)+'">Назад в папку</a></p><p>'+html.escape(str(path.relative_to(p.ROOT)))+'</p>'+preview+'</main>'
    else:
        search=query.get('q',[''])[0][:150].casefold()
        files=list(path.iterdir())
        sort=query.get('sort',['name'])[0]
        files.sort(key=lambda f:(not f.is_dir(),(-f.stat().st_mtime if not f.is_symlink() else 0) if sort=='date' else (-f.stat().st_size if not f.is_symlink() else 0) if sort=='size' else f.name.casefold()))
        entries=''
        for item in files:
            if search and search not in item.name.casefold():continue
            safe=not item.is_symlink()
            label=html.escape(item.name)+('/' if safe and item.is_dir() else '')
            can_open=safe and (item.is_dir() or readable(item))
            link='<a href="/owner/tree?'+quote_query(item)+'">'+label+'</a>' if can_open else label+' <small>Защищено</small>'
            size='—' if item.is_dir() or item.is_symlink() else f'{item.stat().st_size/1024:.1f} КБ'
            entries+='<tr><td>'+link+'</td><td>'+size+'</td><td>'+('Папка' if item.is_dir() else html.escape(item.suffix or 'Файл'))+'</td></tr>'
        parents='<a href="/owner/tree">Сайт</a>'
        current=p.ROOT
        for part in path.relative_to(p.ROOT.resolve()).parts:
            current=current/part;parents+=' / <a href="/owner/tree?'+quote_query(current)+'">'+html.escape(part)+'</a>'
        up='<a class="button secondary" href="/owner/tree?'+quote_query(path.parent)+'">Выше</a>' if path!=p.ROOT.resolve() else ''
        body='<main class="owner-browser"><div class="owner-shortcuts"><a href="/owner/tree">Файлы сайта</a><a href="/owner/tree?path=private%2Flibrary">Материалы модулей</a><a href="/owner/tree?path=private%2Fcourses">Исходники модулей</a><a href="/owner/tree?path=private">Служебное дерево</a></div><div class="owner-title"><h1>Проводник сайта</h1><a class="button secondary" href="/">Материалы</a>'+up+'</div><nav>'+parents+'</nav><form method="get" class="owner-toolbar"><input type="hidden" name="path" value="'+html.escape(str(path.relative_to(p.ROOT.resolve())),quote=True)+'"><input type="search" name="q" value="'+html.escape(search,quote=True)+'" placeholder="Поиск в текущей папке" aria-label="Поиск"><select name="sort" aria-label="Сортировка"><option value="name">По имени</option><option value="date"'+(' selected' if sort=='date' else '')+'>По дате</option><option value="size"'+(' selected' if sort=='size' else '')+'>По размеру</option></select><button>Найти</button></form><div class="owner-table"><table><thead><tr><th>Название</th><th>Размер</th><th>Тип</th></tr></thead><tbody>'+entries+'</tbody></table></div></main>'
    return p.response(start,p.page('Проводник сайта',body+STYLE),headers=[('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")])

def quote_query(path,mode=None):
    from urllib.parse import urlencode
    args={'path':str(path.relative_to(p.ROOT.resolve()))}
    if mode:args['mode']=mode
    return html.escape(urlencode(args),quote=True)

STYLE='''<style>
.owner-shortcuts{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}.owner-shortcuts a{padding:9px 13px;border:1px solid #6b583c;border-radius:8px;text-decoration:none;font-size:13px}.owner-shortcuts a:hover{background:#a67b2633}
.owner-browser{max-width:1450px;padding:24px clamp(14px,3vw,40px);margin:auto;min-height:60dvh;box-sizing:border-box}.owner-browser h1{font-size:clamp(24px,3vw,34px);margin:0}.owner-title{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px}.owner-title h1{flex:1}.owner-browser nav{font-size:14px;overflow-wrap:anywhere}.owner-toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:20px 0}.owner-toolbar input[type=search]{flex:1;min-width:170px}.owner-toolbar input,.owner-toolbar select{padding:10px;font:inherit;box-sizing:border-box}.owner-table{overflow:auto;border:1px solid #6b583c;border-radius:12px}.owner-table table{width:100%;border-collapse:collapse;font-size:14px;background:transparent}.owner-table td,.owner-table th{padding:11px 16px;text-align:left;border:0;border-bottom:1px solid #6b583c}.owner-table td:first-child{width:75%;overflow-wrap:anywhere}.owner-table td small{opacity:.5}.source-preview{padding:20px;border:1px solid #6b583c;border-radius:12px;max-height:70dvh;overflow:auto;tab-size:4;background:#151515;color:#efdfc4;font:13px/1.6 monospace}.owner-browser>img,.owner-browser>video{display:block;max-width:100%;max-height:75dvh;margin:16px auto}.owner-browser>video{width:100%;background:#000}.owner-table tr:hover{background:#a67b2622}@media(max-width:600px){.owner-table td,.owner-table th{padding:9px}.owner-toolbar{gap:7px}.owner-toolbar input[type=search]{flex-basis:100%}}
</style>'''
