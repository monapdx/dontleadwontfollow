import json, html, re
from pathlib import Path
from markdown_it import MarkdownIt
from urllib.parse import quote, urljoin, urlsplit
from datetime import date, datetime, timezone
from email.utils import format_datetime
import xml.etree.ElementTree as ET
from webmention_links import render_mentions, article_url, LOCAL_HOSTS
root=Path('_site')
items=json.loads(Path('articles.json').read_text())
template=Path('ethos.html').read_text()
esc=lambda x:html.escape(str(x),quote=True)
def url(a): return a.get('url') or '/ethos/'+quote(a['slug'])+'.html'
markdown = MarkdownIt('commonmark', {'html': False}).enable(['table', 'strikethrough'])
def body(s):
    return markdown.render(s)
def row(a):
    return '<a class="entry" data-topics="'+esc(json.dumps(a['topics']))+'" href="'+esc(url(a))+'"><strong>'+esc(a['id'])+'</strong><span>'+esc(a['title'])+'<small>'+esc(' · '.join(a['topics']))+'</small></span>→</a>'
featured=next((a for a in items if a.get('featured')),None)
feature='' if not featured else '<div class="feature"><small>FEATURED ARTICLE / '+esc(featured['id'])+'</small><h2>'+esc(featured['title'])+'</h2><p>'+esc(featured['summary'])+'</p><a class="read" href="'+esc(url(featured))+'">READ ARTICLE →</a></div>'
topics=sorted({t for a in items for t in a['topics']})
page=template.replace('<div id="featured"></div>','<div id="featured">'+feature+'</div>').replace('Loading…',''.join(row(a) for a in items) or 'No articles yet.').replace('<div id="topics"></div>','<div id="topics"><button aria-pressed="true">All</button>'+''.join('<button aria-pressed="false">'+esc(t)+'</button>' for t in topics)+'</div>')
page=page.replace('</body>',"""<script>document.querySelectorAll('#topics button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#topics button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));document.querySelectorAll('.entry').forEach(x=>x.hidden=b.textContent!=='All'&&!JSON.parse(x.dataset.topics).includes(b.textContent));});</script></body>""").replace('</style>','[hidden]{display:none!important}</style>',1)
(root/'ethos.html').write_text(page)
for a in items:
    if a.get('url'):
        related = render_mentions(a)
        if related:
            permalink = urlsplit(article_url(a))
            dest = root / permalink.path.lstrip('/')
            if (permalink.hostname not in LOCAL_HOSTS
                    or root.resolve() not in dest.resolve().parents
                    or not dest.is_file()):
                raise ValueError('Webmention links require a local standalone article')
            page_text = dest.read_text(encoding='utf-8')
            if '<div class="e-content">' not in page_text:
                raise ValueError('Standalone article is missing e-content')
            page_text, count = re.subn(r'(</div>\s*</article>)', lambda m: related+m[1],
                                       page_text, count=1)
            if count != 1:
                raise ValueError('Could not insert Webmention links into standalone article')
            dest.write_text(page_text, encoding='utf-8')
        continue
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',a['slug']): raise ValueError('Invalid slug')
    article='<main class="article-body"><a href="/ethos.html">← Ethos</a><article class="h-entry"><small>ETHOS / '+esc(a['id'])+'</small><h1 class="p-name">'+esc(a['title'])+'</h1><p class="p-summary">'+esc(a['summary'])+'</p><p>By <a class="p-author h-card" href="/">Ash</a> · <time class="dt-published">'+esc(a['date'])+'</time></p>'+('<p>Revised <time class="dt-updated">'+esc(a['updated'])+'</time></p>' if a.get('updated') else '')+'<a class="u-url" href="'+esc(url(a))+'">Permalink</a><div class="e-content">'+body(a['body'])+render_mentions(a)+'</div></article><section id="webmentions" class="wm-section" hidden></section></main>'
    p=re.sub(r'<main id="main">.*?</main>',lambda _:article,template,flags=re.S).replace('Ethos // DLWF',esc(a['title'])+' // DLWF').replace('https://dontleadwontfollow.com/ethos.html','https://dontleadwontfollow.com'+url(a)).replace('href="./"','href="/"').replace('href="./feed.json"','href="/feed.json"').replace('</body>','<script defer src="/assets/webmentions.js"></script></body>')
    dest=root/url(a).lstrip('/');dest.parent.mkdir(exist_ok=True);dest.write_text(p)


# Generate the Ethos-only RSS feed from the same articles used to render the site.
# The existing page build runs this after copying the standalone HTML articles.
base = 'https://dontleadwontfollow.com/'
atom = 'http://www.w3.org/2005/Atom'
content_ns = 'http://purl.org/rss/1.0/modules/content/'
dc = 'http://purl.org/dc/elements/1.1/'
ET.register_namespace('atom', atom)
ET.register_namespace('content', content_ns)
ET.register_namespace('dc', dc)

def absolute_links(rendered, permalink):
    # Feed readers may not resolve links relative to the article's URL.
    return re.sub(r'(\b(?:href|src)=)(["\'])(.*?)\2',
                  lambda m: m[1] + m[2] + esc(urljoin(permalink, html.unescape(m[3]))) + m[2],
                  rendered, flags=re.I)

def feed_body(a, permalink):
    if a.get('body'):
        rendered = body(a['body']) + render_mentions(a)
    else:
        # Older Ethos posts can be standalone HTML rather than Markdown.
        path = root / urlsplit(permalink).path.lstrip('/')
        if urlsplit(permalink).netloc == urlsplit(base).netloc and path.is_file():
            match = re.search(r'<div class="e-content">(.*?)</div>\s*</article>',
                              path.read_text(encoding='utf-8'), flags=re.S)
            if match:
                rendered = match[1]
            else:
                return ''
        else:
            return ''
    return absolute_links(rendered, permalink)

rss = ET.Element('rss', version='2.0')
channel = ET.SubElement(rss, 'channel')
def put(parent, tag, value):
    ET.SubElement(parent, tag).text = value

put(channel, 'title', 'Ethos // DLWF')
put(channel, 'link', base + 'ethos.html')
put(channel, 'description', 'A collection of enduring ideas, personal philosophies and arguments that inform how I think, create and exist.')
put(channel, 'language', 'en')
ET.SubElement(channel, '{'+atom+'}link', href=base+'ethos.xml',
              rel='self', type='application/rss+xml')
for a in sorted(items, key=lambda a: (a['date'], a['id']), reverse=True):
    permalink = urljoin(base, url(a))
    item = ET.SubElement(channel, 'item')
    put(item, 'title', a['title'])
    put(item, 'link', permalink)
    ET.SubElement(item, 'guid', isPermaLink='true').text = permalink
    dt = datetime.combine(date.fromisoformat(a['date']), datetime.min.time(), tzinfo=timezone.utc)
    put(item, 'pubDate', format_datetime(dt, usegmt=True))
    put(item, '{'+dc+'}creator', 'Ash')
    for topic in a.get('topics', []):
        put(item, 'category', topic)
    rendered = feed_body(a, permalink)
    put(item, 'description', esc(a['summary']) if a.get('summary') else rendered or esc(a['title']))
    if rendered:
        put(item, '{'+content_ns+'}encoded', rendered)
ET.indent(rss)
ET.ElementTree(rss).write(root/'ethos.xml', encoding='utf-8', xml_declaration=True)
