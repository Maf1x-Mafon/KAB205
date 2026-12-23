import base64


# A compact tab mark. The full wordmark is unreadable at 16 px.
_WINTER = """<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
<rect width="64" height="64" rx="14" fill="#13243b"/>
<path fill="#f46a48" d="M32 25l16-10q3-2 3 2v22H32z"/>
<path fill="#ffb02e" d="M12 39h16v16c-6-8-16 0-16-11zm20 3h19c-2 12-11 3-19 13z"/>
<path fill="#ffce55" d="M51 45q1 7 8 8-7 1-8 8-1-7-8-8 7-1 8-8"/>
<path fill="#f13c40" d="M6 17C8 3 19 1 36 22L15 27l1-12-7 4z"/>
<path fill="#b21d31" d="M15 23l1-8 5-2-2 10z"/>
<path fill="#fff3d4" d="M12 22h16v14H12z"/>
<path fill="#fff" d="M13 18q10-6 22 1c4 2 2 8-2 7q-10-4-18-1c-5 2-7-5-2-7z"/>
<circle cx="7" cy="18" r="5" fill="#fff"/>
<g fill="#e1f7ff"><circle cx="6" cy="34" r="2.6"/><circle cx="58" cy="25" r="2.2"/><circle cx="8" cy="49" r="1.9"/><circle cx="58" cy="39" r="1.7"/>
<path d="M43 3v12m-5-9 10 6m-10 0 10-6" fill="none" stroke="#dcf7ff" stroke-width="2.6" stroke-linecap="round"/>
<path d="M.6 54q6-1 12 3 9 4 17 2 8-2 14 1 10 3 19-4Q59 64 50 64H14Q4 64 .6 54z"/></g></svg>"""
_TAB='<link rel="icon" type="image/svg+xml" sizes="any" href="data:image/svg+xml;base64,'+base64.b64encode(_WINTER.encode()).decode()+'">'


def brand(winter):
 return _TAB if winter else '<link rel="icon" href="/college.png">'


def icon(number):
 svg='<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><rect x="2" y="2" width="60" height="60" rx="17" fill="#12100e"/><rect x="4" y="4" width="56" height="56" rx="15" fill="none" stroke="#f1a627" stroke-width="2"/><text x="32" y="44" text-anchor="middle" fill="#f1a627" font-family="Arial,sans-serif" font-weight="700" font-size="'+('36' if number<100 else '27')+'">'+str(number)+'</text></svg>'
 return '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()+'">'
def numbered(page,number):
 import re
 page=re.sub(r'<link\b[^>]*rel=["\x27](?:shortcut )?icon["\x27][^>]*>','',page,flags=re.I)
 return re.sub(r'</head\s*>',lambda m:icon(number)+'</head>',page,count=1,flags=re.I)
