"""Unlisted public viewing page and a theme-independent branded QR."""
import json
import re
from pathlib import Path
import portal as p

FOLDER=p.ROOT/'private/public-feedback'

def route(env,start):
    if env.get('HTTP_HOST')!='disk.kab205.test' and env.get('PATH_INFO')!='/public/feedback-qr.png':return None
    config=FOLDER/'config.json'
    if not config.is_file():return None
    value=json.loads(config.read_text())
    path=env.get('PATH_INFO','')
    video_path='/watch/'+value['token']+'/video.mp4'
    if path not in ('/public/feedback-qr.png','/watch/'+value['token'],video_path):return None
    if env['REQUEST_METHOD'] not in ('GET','HEAD'):return p.response(start,'','405 Method Not Allowed')
    if path=='/public/feedback-qr.png':
        return p.response(start,(FOLDER/'qr.png').read_bytes() if env['REQUEST_METHOD']=='GET' else b'',content_type='image/png')
    if path==video_path:
        import disk_portal
        return disk_portal.stream(env,lambda status,headers:start(status,headers+[('X-Robots-Tag','noindex, nofollow')]),FOLDER/'video.mp4')
    body='<main class="feedback-video-page"><div class="feedback-video-frame"><video controls playsinline preload="metadata" src="'+video_path+'" aria-label="Видео"></video></div></main><style>.feedback-video-page{max-width:1000px;margin:40px auto;padding:0 18px}.feedback-video-frame{aspect-ratio:16/9;overflow:hidden;border:1px solid #81633b;border-radius:12px;background:#000}.feedback-video-frame video{display:block;width:100%;height:100%;object-fit:contain}</style>'
    return p.response(start,p.page('Видео',body),headers=[('X-Robots-Tag','noindex, nofollow, noarchive'),('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")])
