"""Minimal same-site session handoff without the full portal shell."""
import re,html

def page(body,destination="Учебные модули"):
 heading="Переход в раздел «"+html.escape(destination)+"»…"
 forms=re.findall(r'<form\b.*?</form>',body,re.S|re.I)
 form=forms[0] if forms else ''
 return ('<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Переход</title>'
 '<script>document.documentElement.classList.add("js");try{document.documentElement.dataset.theme=document.cookie.match(/(?:^|; )college_theme=(light|dark)(?:;|$)/)?.[1]||localStorage.getItem("college-theme")||"light"}catch{}</script>'
 '<style>html{background:#f8f5ef;color:#24211b;font:16px/1.5 system-ui}html[data-theme=dark]{background:#121516;color:#eee7dc}body{margin:0;min-height:100dvh;display:grid;place-items:center}main{text-align:center;padding:24px}h1{font-size:20px;font-weight:600}.js form{display:none}.loader{width:26px;height:26px;border:3px solid #8884;border-top-color:#eaaa39;border-radius:50%;margin:0 auto 20px;animation:turn 1s linear infinite}@keyframes turn{to{transform:rotate(360deg)}}@media(prefers-reduced-motion:reduce){.loader{animation:none}}</style></head><body><main><div class="loader" aria-hidden="true"></div><h1>'+heading+'</h1>'+form+'<noscript>Нажмите «Продолжить» для перехода.</noscript></main><script>document.querySelector("form")?.submit();</script></body></html>')
