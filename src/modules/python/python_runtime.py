from pathlib import Path
import json
import portal as p
_packages=None;_package_stamp=None

def accepts_gzip(value):
 weights={}
 for item in value.lower().split(','):
  parts=[part.strip() for part in item.split(';')];name=parts[0]
  try:quality=float(next((part[2:] for part in parts[1:] if part.startswith('q=')),'1'))
  except ValueError:quality=0
  weights[name]=quality
 return weights.get('gzip',weights.get('*',0))>0

def serve(env,start):
 name=env.get('PATH_INFO','').removeprefix('/python-runtime/')
 types={'pyodide.js':'text/javascript','pyodide.asm.mjs':'text/javascript','pyodide.asm.wasm':'application/wasm','python_stdlib.zip':'application/zip','pyodide-lock.json':'application/json','compiler-ui.js':'text/javascript','course-worker.js':'text/javascript','code_check_engine.py':'text/plain'}
 types.update({'college-editor-01.js':'text/javascript','op01-notices.txt':'text/plain'})
 global _packages,_package_stamp
 manifest=p.ROOT/'private/python-runtime/course-packages.json'
 if manifest.is_file():
  stamp=manifest.stat().st_mtime_ns
  if stamp!=_package_stamp:_packages=json.loads(manifest.read_text());_package_stamp=stamp
  if name in _packages:types[name]='application/zip'
 if name not in types:return p.response(start,'','404 Not Found')
 path=Path(__file__).resolve().parent/'private/python-runtime'/name if name in ('college-editor-01.js','op01-notices.txt') else p.ROOT/'private/python-runtime'/name
 if not path.is_file():return p.response(start,'','404 Not Found')
 headers=[('Access-Control-Allow-Origin','*'),('Cache-Control','public, max-age='+('300' if name in ('compiler-ui.js','course-worker.js','code_check_engine.py','pyodide-lock.json') else '31536000, immutable')),('Vary','Accept-Encoding'),('Content-Security-Policy',"default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'")]
 compressed=path.with_name(path.name+'.gz')
 if accepts_gzip(env.get('HTTP_ACCEPT_ENCODING','')) and compressed.is_file() and compressed.stat().st_mtime_ns>=path.stat().st_mtime_ns:
  path=compressed;headers.append(('Content-Encoding','gzip'))
 headers.extend([('Content-Type',types[name]+('; charset=utf-8' if types[name] in ('text/javascript','application/json','text/plain') else '')),('Content-Length',str(path.stat().st_size)),('X-Content-Type-Options','nosniff')])
 handle=path.open('rb');start('200 OK',headers)
 def stream():
  try:
   while True:
    chunk=handle.read(256*1024)
    if not chunk:break
    yield chunk
  finally:handle.close()
 return stream()
