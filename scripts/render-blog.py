import json
import re
from html import escape
from pathlib import Path
from webmention_links import post_url, render_mentions

site = Path("_site")
page = site / "blog.html"
html = page.read_text(encoding="utf-8")
entries = json.loads((site / "updates.json").read_text(encoding="utf-8"))
articles = []
for entry in sorted(entries, key=lambda e: e["date"], reverse=True):
    ident = escape(str(entry["id"]), quote=True)
    url = post_url(entry)
    date = escape(entry["date"], quote=True)
    lines = entry["text"].split("\n")
    marker = lines[0].startswith("╭◉") and lines[-1].startswith("╰")
    label = escape(lines.pop(0)) if marker else date
    end = '<div class="entry-marker">' + escape(lines.pop()) + '</div>' if marker else ""
    body = escape("\n".join(lines))
    related = render_mentions(entry)
    content = f'<div class="e-content"><p>{body}</p>{related}</div>' if related else f'<p class="e-content">{body}</p>'
    articles.append(f'<article class="h-entry" id="{ident}"><a class="u-url permalink" href="{url}"><time class="dt-published" datetime="{date}">{label}</time></a>{content}{end}<span class="p-author h-card" hidden><a class="p-name u-url" href="https://dontleadwontfollow.com/">Ash</a></span></article>')
content = "\n".join(articles) or '<p class="empty">Nothing posted yet.</p>'
html, count = re.subn(r'(<section id="entries"[^>]*>).*?(</section>)', lambda m: m[1] + content + m[2], html, count=1, flags=re.S)
assert count == 1
html, count = re.subn(r'\(async\(\)=>\{.*?\}\)\(\);', '', html, count=1, flags=re.S)
assert count == 1
html = html.replace('<a class="h-card" href="./">Ash</a>', '<a class="h-card" rel="author" href="./">Ash</a>')
html = html.replace('<section id="entries" class="h-feed" aria-label="Updates">', '<section id="entries" class="h-feed" aria-label="Updates"><span class="p-name" hidden>Mental Debris</span>')
page.write_text(html, encoding="utf-8")
