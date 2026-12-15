import json, html, re
from pathlib import Path
from urllib.parse import quote
root=Path('_site')
items=json.loads(Path('articles.json').read_text())
template=Path('ethos.html').read_text()
esc=lambda x:html.escape(str(x),quote=True)
def url(a): return a.get('url') or '/ethos/'+quote(a['slug'])+'.html'
def body(s):
    out=[]
    for p in re.split(r'\n\s*\n',s.strip()):
        if p.startswith('## '): out.append('<h2>'+esc(p[3:])+'</h2>')
        elif p: out.append('<p>'+esc(p)+'</p>')
    return ''.join(out)
def row(a):
    return '<a class="entry" data-topics="'+esc(json.dumps(a['topics']))+'" href="'+esc(url(a))+'"><strong>'+esc(a['id'])+'</strong><span>'+esc(a['title'])+'<small>'+esc(' · '.join(a['topics']))+'</small></span>→</a>'
featured=next((a for a in items if a.get('featured')),None)
feature='' if not featured else '<div class="feature"><small>FEATURED ARTICLE / '+esc(featured['id'])+'</small><h2>'+esc(featured['title'])+'</h2><p>'+esc(featured['summary'])+'</p><a class="read" href="'+esc(url(featured))+'">READ ARTICLE →</a></div>'
topics=sorted({t for a in items for t in a['topics']})
page=template.replace('<div id="featured"></div>','<div id="featured">'+feature+'</div>').replace('Loading…',''.join(row(a) for a in items) or 'No articles yet.').replace('<div id="topics"></div>','<div id="topics"><button aria-pressed="true">All</button>'+''.join('<button aria-pressed="false">'+esc(t)+'</button>' for t in topics)+'</div>')
page=page.replace('</body>',"""<script>document.querySelectorAll('#topics button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#topics button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));document.querySelectorAll('.entry').forEach(x=>x.hidden=b.textContent!=='All'&&!JSON.parse(x.dataset.topics).includes(b.textContent));});</script></body>""").replace('</style>','[hidden]{display:none!important}</style>',1)
(root/'ethos.html').write_text(page)
for a in items:
    if a.get('url'): continue
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',a['slug']): raise ValueError('Invalid slug')
    article='<main class="article-body"><a href="/ethos.html">← Ethos</a><article class="h-entry"><small>ETHOS / '+esc(a['id'])+'</small><h1 class="p-name">'+esc(a['title'])+'</h1><p class="p-summary">'+esc(a['summary'])+'</p><p>By <a class="p-author h-card" href="/">Ash</a> · <time class="dt-published">'+esc(a['date'])+'</time></p>'+('<p>Revised <time class="dt-updated">'+esc(a['updated'])+'</time></p>' if a.get('updated') else '')+'<a class="u-url" href="'+esc(url(a))+'">Permalink</a><div class="e-content">'+body(a['body'])+'</div></article><section id="webmentions" class="wm-section" hidden></section></main>'
    p=re.sub(r'<main id="main">.*?</main>',lambda _:article,template,flags=re.S).replace('Ethos // DLWF',esc(a['title'])+' // DLWF').replace('https://dontleadwontfollow.com/ethos.html','https://dontleadwontfollow.com'+url(a)).replace('href="./"','href="/"').replace('href="./feed.json"','href="/feed.json"').replace('</body>','<script defer src="/assets/webmentions.js"></script></body>')
    dest=root/url(a).lstrip('/');dest.parent.mkdir(exist_ok=True);dest.write_text(p)
