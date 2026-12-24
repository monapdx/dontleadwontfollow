import json, re, subprocess, sys
from pathlib import Path
from html import escape
from urllib.parse import urljoin, urlsplit, unquote
from webmention_links import outgoing_pairs, directory_html, directory_notifications
from html.parser import HTMLParser
import requests

BASE = "https://dontleadwontfollow.com/"
BASELINE = "8212be3fbff6b264958c0b95079dd01bb41f55cf"
def read(commit, path):
    return subprocess.check_output(["git","show",commit+":"+path],text=True)
def pairs(commit):
    sections=json.loads(re.search(r"const sections=(.*?);\s*const modes=",read(commit,"index.html"),re.S).group(1))
    groups=json.loads(read(commit,"links.json"))
    result={}
    for section in sections:
        for name,url in section[3:]:
            result[(BASE,urljoin(BASE,url))]=name
    for group in groups:
        for link in group["links"]:
            result[(BASE+"links.html",urljoin(BASE,link["url"]))]=link["name"]
    return {k:v for k,v in result.items() if urlsplit(k[1]).scheme in ("http","https") and urlsplit(k[1]).hostname not in ("dontleadwontfollow.com","www.dontleadwontfollow.com")}
def render(current, groups):
    p=Path("_site/index.html")
    links="".join('<li><a href="'+escape(target,quote=True)+'">'+escape(name)+'</a></li>' for (src,target),name in current.items() if src==BASE)
    html=p.read_text(encoding="utf-8")
    html=html.replace("</main>",'<noscript><section><h2>Links</h2><ul>'+links+'</ul></section></noscript></main>',1)
    p.write_text(html,encoding="utf-8")

    # Render the link directory as real HTML for JS-free readers and Webmentions.
    p=Path("_site/links.html")
    html=p.read_text(encoding="utf-8")
    html,count=re.subn(r'(<div id="directory"[^>]*>).*?(</div>)',
                       lambda m:m[1]+directory_html(groups)+m[2],html,count=1,flags=re.S)
    assert count==1, "Missing link directory container"
    html,count=re.subn(r"\(async\(\)=>\{const root=document.getElementById\('directory'\).*?\}\)\(\);",
                       "",html,count=1,flags=re.S)
    assert count==1, "Missing client-side directory loader"
    p.write_text(html,encoding="utf-8")


def is_directory_source(source):
    return source.split("#",1)[0] == BASE+"links.html"


class Discovery(HTMLParser):
    endpoint=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("a","link") and "webmention" in (a.get("rel") or "").lower().split() and a.get("href") and not self.endpoint:
            self.endpoint=a["href"]
class SourceLinks(HTMLParser):
    """Verify the link in the relevant article, not just somewhere on the page."""
    def __init__(self, source, target):
        super().__init__()
        self.source, self.target = source, target
        self.fragment = unquote(urlsplit(source).fragment)
        self.articles = []
        self.found = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "article":
            self.articles.append(a.get("id"))
        if tag == "a" and a.get("href") and (not self.fragment or self.fragment in self.articles):
            if urljoin(self.source, a["href"]) == self.target:
                self.found = True

    def handle_endtag(self, tag):
        if tag == "article" and self.articles:
            self.articles.pop()


def discover(session, target):
    with session.get(target, timeout=15, stream=True) as page:
        page.raise_for_status()
        endpoint = next((v.get("url") for v in page.links.values()
                         if "webmention" in v.get("rel", "").lower().split()), None)
        if not endpoint:
            parser = Discovery()
            parser.feed(page.raw.read(1000000, decode_content=True).decode(
                page.encoding or "utf-8", errors="replace"))
            endpoint = parser.endpoint
        if endpoint:
            resolved = urljoin(page.url, endpoint)
            if urlsplit(resolved).scheme in ("http", "https") and urlsplit(resolved).hostname:
                return resolved
    return None


def send_one(session, source, target):
    # The deploy job must have made the source and its selected link public first.
    with session.get(source, timeout=15) as live:
        live.raise_for_status()
        parser = SourceLinks(source, target)
        parser.feed(live.text)
    if not parser.found:
        print("Deferred; link not found on deployed source:", source, target)
        return False
    endpoint = discover(session, target)
    if not endpoint:
        print("No Webmention endpoint:", target)
        return False
    with session.post(endpoint, data={"source": source, "target": target},
                      timeout=15, allow_redirects=False) as response:
        if 200 <= response.status_code < 300:
            print("Accepted:", source, target)
            return True
        print("Not accepted:", target, response.status_code)
        return False


def main():
    current = pairs("HEAD")
    groups = json.loads(Path("links.json").read_text(encoding="utf-8"))
    if "--render" in sys.argv:
        render(current, groups)
        return
    # Keep the existing baseline exclusions for homepage/link-directory entries.
    # Blog entries are opt-in and therefore do not need a historical baseline.
    posts = json.loads(Path("updates.json").read_text(encoding="utf-8"))
    articles = json.loads(Path("articles.json").read_text(encoding="utf-8"))
    explicit, legacy = directory_notifications(groups)
    old_pending = {pair for pair in set(current) - set(pairs(BASELINE))
                   if not is_directory_source(pair[0]) or pair[1] in legacy}
    pending = old_pending | explicit | set(outgoing_pairs(posts, articles))
    ledger = Path(".webmention-state/sent.json")
    ledger.parent.mkdir(exist_ok=True)
    sent = set(tuple(x) for x in json.loads(ledger.read_text())) if ledger.exists() else set()
    # A previously accepted directory notification (even using the old page URL)
    # suppresses a second notification from a newly configured entry permalink.
    directory_sent = {target for source,target in sent if is_directory_source(source)}
    with requests.Session() as session:
        session.headers["User-Agent"] = "DLWF-Webmention/1.0"
        for source, target in sorted(pending - sent):
            if is_directory_source(source) and target in directory_sent:
                continue
            try:
                if send_one(session, source, target):
                    sent.add((source, target))
                    if is_directory_source(source):
                        directory_sent.add(target)
                    ledger.write_text(json.dumps(sorted(sent), indent=2))
            except (requests.RequestException, ValueError) as exc:
                print("Deferred:", target, str(exc))
    ledger.write_text(json.dumps(sorted(sent), indent=2))


if __name__ == "__main__":
    main()
