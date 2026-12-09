import json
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
put(channel, "title", "Mental Debris")
put(channel, "link", base + "blog.html")
put(channel, "description", "Short updates, stray thoughts and observations.")
ET.SubElement(channel, "{"+atom+"}link", href=base+"rss.xml", rel="self", type="application/rss+xml")
feed = {"version":"https://jsonfeed.org/version/1.1","title":"Mental Debris","home_page_url":base+"blog.html","feed_url":base+"feed.json","authors":[{"name":"Ash"}],"items":[]}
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
ET.indent(rss)
ET.ElementTree(rss).write(root/"rss.xml",encoding="utf-8",xml_declaration=True)
(root/"feed.json").write_text(json.dumps(feed,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
