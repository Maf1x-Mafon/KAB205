"""Put the existing portal controls in the first response segment."""
import html
import re


# The legacy course contains its own theme bootstrap. The ordinary
# DOMContentLoaded listener remains a fallback and is already idempotent.
def early_theme(source):
    listener="document.addEventListener('DOMContentLoaded',init);"
    return source.replace(listener,"document.addEventListener('portal-theme-ready',init,{once:true});"+listener,1)


# Keep scripts, templates and cover SVG internals intact. Only move real page
# styles, retaining their original cascade after the base stylesheet.
_STYLES=re.compile(r'<(script|template|svg|style)\b[^>]*>.*?</\1\s*>',re.I|re.S)
def catalog(body,theme):
    header,sep,_=body.partition('</header>')
    if not sep or 'class="admin-header unified-header"' not in header:
        return '',body,theme,''
    if 'data-page="admin"' in header:
        role='staff-portal'
    elif 'data-page="progress"' in header:
        role='student-portal'
    else:
        return '',body,theme,''
    styles=[]
    def extract(m):
        if m[1].lower()!='style':return m[0]
        styles.append(m[0])
        return ''
    body=_STYLES.sub(extract,body)
    # Bind the theme switch in its final header slot as soon as it exists.
    ready="""<script>
    document.dispatchEvent(new Event('portal-theme-ready'));
    {const toggle=document.getElementById('theme-toggle'),slot=document.querySelector('.unified-header .header-notifications');
     if(toggle&&slot)slot.prepend(toggle)}
    </script>"""
    body=body.replace('</header>','</header>'+ready,1)
    # The filter and seasonal cover artwork are built by inline scripts.
    # Avoid painting the unfiltered grid while that markup is still in flight.
    # Identical cover rules are repeated by each card. Keep the last copy
    # so that intervening selectors retain their original priority.
    sheet=''.join(reversed(dict.fromkeys(reversed(styles))))+"""<style>
    html[data-catalog-setup] body>main.catalog{visibility:hidden}
    </style><script>
    document.documentElement.setAttribute('data-catalog-setup','');
    document.addEventListener('DOMContentLoaded',()=>document.documentElement.removeAttribute('data-catalog-setup'),{once:true});
    </script>"""
    return sheet,body,early_theme(theme),' class="'+role+'"'


_NAV_READY=r"""<script>
(()=>{
 const nav=document.querySelector('body>nav[aria-label="Оглавление"]');
 const links=[...nav.querySelectorAll('a[data-lesson-hash]')];
 // The export handler is defined by the original course, after the work
 // payload. Keep any single early request until it can use that handler.
 const download=nav.querySelector('.export-work');
 let requested=false;
 const deferExport=e=>{
   e.preventDefault();e.stopImmediatePropagation();requested=true;
 };
 if(download){
   download.addEventListener('click',deferExport,true);
   document.addEventListener('DOMContentLoaded',()=>{
     download.removeEventListener('click',deferExport,true);
     if(requested)download.click();
   },{once:true});
 }
 const preview=document.createElement('style');
 function select(){
   const link=links.find(a=>a.dataset.lessonHash===location.hash)||links[links.length-1];
   if(!link)return;
   for(const a of links){
     if(a===link)a.setAttribute('aria-current','page');
     else a.removeAttribute('aria-current');
   }
   const index=links.indexOf(link);
   preview.textContent='body>main>.lesson-page{display:none!important}body>main>#lesson-'+index+'{display:block!important}';
 }
 // Only the staff's own preview has unrestricted links. The original
 // lesson controller takes over once the complete document is parsed.
 document.head.append(preview);
 for(const a of links){
   a.href=a.dataset.lessonHash;
   a.removeAttribute('aria-disabled');
   a.classList.remove('locked');
 }
 select();
 window.addEventListener('hashchange',select);
 window.addEventListener('module-ui-update',()=>{
    window.removeEventListener('hashchange',select);
    preview.remove();
 },{once:true});
 document.dispatchEvent(new Event('portal-theme-ready'));
 document.dispatchEvent(new Event('portal-sidebar-ready'));
 document.body.removeAttribute('data-early-sidebar');
})();
</script>""".encode()


def teaching_panel(prefix,suffix,identity,sidebar,decoration,tools,personal):
    """Build the final sidebar before parsing any of the 72 lesson bodies."""
    start,navend,content=prefix.partition(b'</nav>')
    home=re.search(rb'<a href="/modules"[^>]*>[^<]*</a>',suffix)
    if not navend or not home or b'<nav aria-label=' not in start:
        return prefix,suffix.replace(b'</body>',sidebar+decoration+tools+personal+b'</body>',1)
    start=early_theme(start.decode()).encode()
    start=start.replace(b'<body>',b'<body class="staff-lesson has-lesson-drawer" data-early-sidebar>',1)
    start=start.replace(b'<p class="work-identity"></p>',
        b'<p class="work-identity">'+html.escape(identity).encode()+b'</p>',1)
    start=start.replace(b'</head>',b'''<style>
        body[data-early-sidebar]>nav{visibility:hidden}
        body>nav .change-profile,body>nav .course-progress{display:none!important}
        </style></head>''',1)
    # Resize can start immediately. The diagram viewer and the dockable
    # editors still scan the complete content in their usual position.
    resize,sep,editors=sidebar.partition(b'</script>')
    if not sep:resize,editors=b'',sidebar
    top=start+navend+home[0]+resize+sep+decoration+tools+personal+_NAV_READY
    suffix=suffix[:home.start()]+suffix[home.end():]
    return top+content,suffix.replace(b'</body>',editors+b'</body>',1)
