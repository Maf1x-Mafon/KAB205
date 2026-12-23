"""Responsive layout for one student's administration page."""

STYLE = """<style>
#student-desk{
  --gutter:clamp(16px,1.45vw,30px);
  --inset:clamp(18px,1.75vw,32px);
  display:grid;grid-template-columns:minmax(0,1fr);gap:var(--gutter);
  width:100%;max-width:none;margin:0;overflow:visible;
  padding:clamp(18px,2.1vw,42px) clamp(18px,2.8vw,64px) calc(95px + env(safe-area-inset-bottom));
  overflow-wrap:anywhere;
}
#student-desk :is(.profile-card,form,label,.secret,.portal-select,.student-account,.student-title){
  min-width:0;max-width:none;width:100%;box-sizing:border-box
}
#student-desk :is(.student-title,.student-account){display:grid;align-content:start;gap:var(--gutter)}
#student-desk .student-title{gap:10px;justify-items:start;align-self:center}
#student-desk .student-title a{font-size:15px;font-weight:600;text-underline-offset:4px}
#student-desk .student-title h1{font-size:clamp(27px,2.65vw,48px);margin:0;line-height:1.13;letter-spacing:-.035em}
#student-desk .student-title p{margin:0;font-size:16px;line-height:1.4;font-weight:650}
#student-desk .profile-card{padding:var(--inset);margin:0;gap:12px;min-width:0}
#student-desk .profile-card h2{margin:0;font-size:clamp(20px,1.5vw,26px);line-height:1.22;letter-spacing:-.02em}
#student-desk .profile-card p{margin:0;font-size:15px;line-height:1.5}
#student-desk .profile-card button:not(.portal-select-trigger):not([role=option]){
  margin:0;min-height:44px;max-width:100%;white-space:normal;line-height:1.35;
}
#student-desk :is(button,textarea,select,.portal-select-trigger){min-width:0;overflow-wrap:anywhere}
#student-desk .portal-select-trigger,#student-desk select{max-width:100%;white-space:normal!important;line-height:1.4}
#student-desk .portal-select-trigger:after{flex:none}
#student-desk .portal-select-options{min-width:0}
#student-desk .portal-select-options [role=option]{white-space:normal;overflow-wrap:anywhere}
#student-desk .student-status{
  display:flex;flex-flow:row wrap;align-items:center;gap:10px 16px;padding-block:18px;container-type:inline-size
}
#student-desk .student-status h2{font-size:18px}
#student-desk .student-status p{font-weight:650;display:inline-flex;gap:7px;align-items:center}
#student-desk .student-status p:before{content:"";width:9px;height:9px;border-radius:50%;background:#239b69}
#student-desk .student-status:has(button[value="0"]) p:before{background:#d25137}
#student-desk .student-status form{margin-left:auto;max-width:100%;width:auto}
#student-desk .student-status button{font-size:15px;padding:10px 14px}
#student-desk .student-status button[value="1"]{background:transparent;border:1px solid #c06048;color:inherit}
#student-desk .student-status button[value="1"]:hover{background:#b7462e;color:white}
@container(max-width:480px){
  #student-desk .student-status form,#student-desk .student-status button{width:100%;margin:0}
  #student-desk .student-status p{margin-left:auto}
}
#student-desk #lesson-access{align-self:stretch;scroll-margin-top:105px}
#student-desk #lesson-access .grant-tabs{margin:0;gap:8px;align-items:stretch}
#student-desk #lesson-access .grant-tabs a{max-width:100%;min-width:0;font-size:15px;padding:9px 13px}
#student-desk #lesson-access .grant-tabs a:hover{border-color:#db9312}
#student-desk #lesson-access .grant-tabs a[aria-current]{color:#21190c;background:#f1a627;border-color:#f1a627}
#student-desk #lesson-access label{margin:0;gap:5px}
#student-desk #lesson-access .grant-info [data-current]{margin-bottom:4px}
#student-desk #lesson-access small{font-size:14px;line-height:1.45}
#student-desk #student-password form,#student-desk #student-password>a{max-width:none;width:100%}
#student-desk #student-password>a{display:flex;align-items:center;justify-content:center;text-align:center;font-size:15px}
#student-desk #student-password .secret input{margin-top:0}
#student-desk .student-account form>button{width:100%}
#student-desk .student-account section:not(#student-password) button{background:#b7462e;color:#fff}
#student-desk .student-account section:not(#student-password) button:hover{background:#943724}
#student-desk .student-reset-panel{grid-column:1/-1}
#student-desk #reset-selection{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;align-items:start}
#student-desk #reset-selection label{grid-template-columns:minmax(0,1fr);gap:5px;margin:0}
#student-desk #reset-selection textarea{resize:vertical;font:inherit;font-size:16px;font-weight:400}
#student-desk .reset-range{grid-column:1/-1;gap:16px;grid-template-columns:minmax(0,1fr)}
#student-desk #reset-selection>button{align-self:end;min-height:48px;width:100%}
@media(min-width:760px){
  #student-desk #reset-selection,#student-desk .reset-range{grid-template-columns:repeat(2,minmax(0,1fr))}
  #student-desk #reset-selection>label:last-of-type{grid-column:1/-1}
  #student-desk #reset-selection>button{grid-column:2}
  #student-desk #reset-selection>label:nth-of-type(3){grid-column:1/-1}
}
@media(min-width:1024px){
  #student-desk{grid-template-columns:minmax(0,1.65fr) minmax(355px,1fr)}
  #student-desk .student-status{align-self:center}
  #student-desk #lesson-access{grid-column:1}
  #student-desk #lesson-access:last-child,#student-desk #lesson-access:not(:has(~ .student-account)){grid-column:1/-1}
  #student-desk .student-account{grid-column:2}
  #student-desk .student-waiting{grid-column:1/-1}
  #student-desk #reset-selection{grid-template-columns:repeat(3,minmax(0,1fr))}
  #student-desk #reset-selection>label:nth-of-type(3){grid-column:3;grid-row:1}
  #student-desk #reset-selection>label:last-of-type{grid-column:1/3}
  #student-desk #reset-selection>button{grid-column:3}
}
@media(max-width:600px){
  #student-desk{padding-inline:clamp(12px,3.4vw,18px);--inset:clamp(14px,4.2vw,20px);--gutter:14px}
  #student-desk .student-status{justify-content:space-between}
  #student-desk .student-status form,#student-desk .student-status button{width:100%;margin:0}
  #student-desk #lesson-access{scroll-margin-top:12px}
  #student-desk #lesson-access .grant-actions button{flex:1 1 100%}
}
</style>"""


def render(content):
    """Group existing controls without changing their forms, actions or scripts."""
    nav, start, body = content.partition('<main class="catalog">')
    head, access, tail = body.partition('<section class="profile-card">')
    status, end, rest = tail.partition('</section>')
    if not start or not access or not end:
        return content
    body = ('<div class="student-title">' + head + '</div>'
            '<section class="profile-card student-status">' + status + end)
    # The empty module list also needs the same account column.
    rest = rest.replace('<section class="profile-card" id="lesson-access">',
                        '<section id="lesson-access" class="profile-card">', 1)
    account, lessons, tail = rest.partition('<section id="lesson-access"')
    if lessons:
        settings, reset, tail = tail.partition('<section class="profile-card student-reset-panel">')
        body += lessons + settings.removesuffix('</main>')
        if account.strip():
            body += '<div class="student-account">' + account + '</div>'
        body += reset + tail if reset else '</main>'
    else:
        body += rest.replace('<section class="profile-card">',
                             '<section class="profile-card student-waiting">', 1)
    return nav + STYLE + '<main class="catalog" id="student-desk">' + body
