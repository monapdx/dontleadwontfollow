import json
import subprocess
import re
import hashlib
from urllib.parse import urljoin
from pathlib import Path
from datetime import date, datetime, timezone
from email.utils import format_datetime
import xml.etree.ElementTree as ET
from urllib.parse import quote

root = Path(__file__).resolve().parent.parent
base = "https://dontleadwontfollow.com/"
posts = sorted(json.loads((root / "updates.json").read_text(encoding="utf-8")), key=lambda p: p["date"], reverse=True)
atom = "http://www.w3.org/2005/Atom"
ET.register_namespace("atom", atom)
rss = ET.Element("rss", version="2.0")
channel = ET.SubElement(rss, "channel")
def put(parent, tag, value):
    ET.SubElement(parent, tag).text = value
put(channel, "title", "Don’t Lead. Won’t Follow.")
put(channel, "link", base)
put(channel, "description", "New posts, projects, tools and links.")
ET.SubElement(channel, "{"+atom+"}link", href=base+"rss.xml", rel="self", type="application/rss+xml")
feed = {"version":"https://jsonfeed.org/version/1.1","title":"Don’t Lead. Won’t Follow.","home_page_url":base,"feed_url":base+"feed.json","authors":[{"name":"Ash"}],"items":[]}
for p in posts:
    url = base + "blog.html#" + quote(str(p["id"]), safe="")
    dt = datetime.combine(date.fromisoformat(p["date"]), datetime.min.time(), tzinfo=timezone.utc)
    body = p["text"]
    item = ET.SubElement(channel, "item")
    put(item,"link",url)
    put(item,"guid",url)
    put(item,"description",body)
    put(item,"pubDate",format_datetime(dt,usegmt=True))
    feed["items"].append({"id":url,"url":url,"content_text":body,"date_published":dt.isoformat()})
# Reconstruct additions from first-parent history, starting with the current
# collection as a baseline. Existing links are not announced retroactively.
baseline = "24aa24af94ce9588a2d8d1f19b743ed22f81de4c"
def git(*args):
    return subprocess.check_output(["git", *args], cwd=root, text=True, encoding="utf-8").strip()
def snapshot(commit):
    html = git("show", commit + ":index.html")
    sections = json.loads(re.search(r"const sections=(.*?);\s*const modes=", html, re.S).group(1))
    groups = json.loads(git("show", commit + ":links.json"))
    result = {}
    for section in sections:
        for name, url in section[3:]:
            result[urljoin(base,url)] = (section[0],name,"")
    for group in groups:
        for link in group["links"]:
            result[urljoin(base,link["url"])] = ("Tools I Use / "+group["category"],link["name"],link.get("description",""))
    return result
seen = set(snapshot(baseline))
for commit in git("rev-list","--first-parent","--reverse",baseline+"..HEAD","--","index.html","links.json").splitlines():
    current = snapshot(commit)
    stamp = datetime.fromisoformat(git("show","-s","--format=%cI",commit))
    for url in sorted(current.keys()-seen):
        category,name,description = current[url]
        identifier = base+"#link-"+hashlib.sha256(url.encode()).hexdigest()
        title = "Added to "+category+": "+name
        body = description or "New link: "+name
        item = ET.SubElement(channel,"item")
        put(item,"title",title)
        put(item,"link",url)
        ET.SubElement(item,"guid",isPermaLink="false").text = identifier
        put(item,"description",body)
        put(item,"category",category)
        put(item,"pubDate",format_datetime(stamp.astimezone(timezone.utc),usegmt=True))
        feed["items"].append({"id":identifier,"url":url,"title":title,"content_text":body,"date_published":stamp.isoformat(),"tags":[category]})
    seen.update(current)
feed["items"].sort(key=lambda x: datetime.fromisoformat(x["date_published"]),reverse=True)
from email.utils import parsedate_to_datetime
entries = channel.findall("item")
for item in entries:
    channel.remove(item)
for item in sorted(entries,key=lambda x:parsedate_to_datetime(x.findtext("pubDate")),reverse=True):
    channel.append(item)
ET.indent(rss)
ET.ElementTree(rss).write(root/"rss.xml",encoding="utf-8",xml_declaration=True)
(root/"feed.json").write_text(json.dumps(feed,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
