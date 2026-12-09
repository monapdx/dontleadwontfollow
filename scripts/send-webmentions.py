import json, re, subprocess, sys
from pathlib import Path
from html import escape
from urllib.parse import urljoin, urlsplit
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
current=pairs("HEAD")
if "--render" in sys.argv:
    for source,file in [(BASE,"index.html"),(BASE+"links.html","links.html")]:
        p=Path("_site")/file
        links="".join('<li><a href="'+escape(target,quote=True)+'">'+escape(name)+'</a></li>' for (src,target),name in current.items() if src==source)
        html=p.read_text(encoding="utf-8")
        html=html.replace("</main>",'<noscript><section><h2>Links</h2><ul>'+links+'</ul></section></noscript></main>',1)
        p.write_text(html,encoding="utf-8")
    sys.exit()
class Discovery(HTMLParser):
    endpoint=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("a","link") and "webmention" in (a.get("rel") or "").lower().split() and a.get("href") and not self.endpoint:
            self.endpoint=a["href"]
ledger=Path(".webmention-state/sent.json")
ledger.parent.mkdir(exist_ok=True)
sent=set(tuple(x) for x in json.loads(ledger.read_text())) if ledger.exists() else set()
session=requests.Session()
session.headers["User-Agent"]="DLWF-Webmention/1.0"
for source,target in sorted(set(current)-set(pairs(BASELINE))-sent):
    try:
        page=session.get(target,timeout=15,stream=True)
        page.raise_for_status()
        endpoint=page.links.get("webmention",{}).get("url")
        if not endpoint:
            parser=Discovery()
            parser.feed(page.raw.read(1000000,decode_content=True).decode(page.encoding or "utf-8",errors="replace"))
            endpoint=parser.endpoint
        final_url=page.url
        page.close()
        if not endpoint: continue
        endpoint=urljoin(final_url,endpoint)
        if urlsplit(endpoint).scheme not in ("http","https"): continue
        # Verify that the deployed source contains the actual target link.
        live=session.get(source,timeout=15)
        live.raise_for_status()
        if escape(target,quote=True) not in live.text: continue
        response=session.post(endpoint,data={"source":source,"target":target},timeout=15,allow_redirects=False)
        if response.status_code in (200,201,202):
            sent.add((source,target))
            ledger.write_text(json.dumps(sorted(sent),indent=2))
            print("Accepted:",target)
        else: print("Not accepted:",target,response.status_code)
    except requests.RequestException as exc:
        print("Deferred:",target,str(exc))
ledger.write_text(json.dumps(sorted(sent),indent=2))
