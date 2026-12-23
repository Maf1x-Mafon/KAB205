"""Fixed inline interface illustrations, with no external image requests."""
import hashlib,html
PATHS={
'arcade':'<path d="M7 6h10q3 0 4 5l1 6q-1 4-4 1l-3-3H9l-3 3q-3 3-4-1l1-6q1-5 4-5Z M6 10.5h4 M8 8.5v4 M15 11.5h.1 M18 9.5h.1"/>',
'messenger':'<path d="M4 4h16v12H9l-5 4z"/><path d="M8 8h8M8 12h5"/>',
'modules':'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
'materials':'<path d="M3 7V4h7l3 3h8v13H3z"/>',
'admin':'<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="3"/><circle cx="15" cy="17" r="3"/>',
'backups':'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
'profile':'<circle cx="12" cy="7" r="4"/><path d="M4 22v-3a8 8 0 0 1 16 0v3"/>',
'progress':'<path d="M4 20V4m0 16h17M8 15l4-5 4 2 5-7"/>',
'folder':'<path d="M2 7V4h8l3 3h9v13H2z"/>',
'file':'<path d="M5 2h9l5 5v15H5zM14 2v6h5M8 13h8M8 17h6"/>',
'video':'<rect x="2" y="4" width="20" height="16" rx="3"/><path d="m10 8 6 4-6 4z"/>',
'image':'<rect x="2" y="3" width="20" height="18" rx="3"/><circle cx="8" cy="8" r="2"/><path d="m3 19 6-7 4 4 3-4 5 7"/>',
'lock':'<rect x="5" y="10" width="14" height="12" rx="2"/><path d="M8 10V6a4 4 0 0 1 8 0v4"/>',
'home':'<path d="m2 10 10-8 10 8M5 9v13h14V9M10 22v-8h4v8"/>'
}
def icon(kind,css='ui-icon'):
 return '<svg class="'+css+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+PATHS.get(kind,PATHS['file'])+'</svg>'
def backup(name,meta):
 color=['#f0ab32','#49a9a0','#6c9cdf','#a88bdd'][int(hashlib.sha256(name.encode()).hexdigest()[:4],16)%4]
 date=html.escape(meta.get('created','')[:10])
 return '<div class="backup-thumbnail" style="--backup-accent:'+color+'">'+icon('backups')+'<span><b>Снимок системы</b><small>'+date+'</small></span><i>ZIP</i></div>'
