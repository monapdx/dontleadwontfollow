"""Explicit outgoing Webmention links shared by the renderers and sender."""
from html import escape
from urllib.parse import quote, urljoin, urlsplit

BASE = "https://dontleadwontfollow.com/"
LOCAL_HOSTS = {"dontleadwontfollow.com", "www.dontleadwontfollow.com"}
RELATIONSHIPS = {
    "mention": ("Mentions", None),
    "reply": ("In reply to", "u-in-reply-to"),
    "like": ("Liked", "u-like-of"),
    "bookmark": ("Bookmarked", "u-bookmark-of"),
    "repost": ("Reposted", "u-repost-of"),
}


def mentions(entry):
    """Yield valid, unique external links; treat older entries as having none."""
    seen = set()
    for item in entry.get("webmentions", []):
        target = item["target"].strip()
        info = urlsplit(target)
        relation = item.get("relationship", "mention")
        if (info.scheme not in ("http", "https") or not info.hostname
                or info.hostname in LOCAL_HOSTS or info.username is not None
                or info.password is not None):
            raise ValueError("Webmention target must be an external HTTP(S) URL")
        if relation not in RELATIONSHIPS:
            raise ValueError("Invalid Webmention relationship")
        if target in seen:
            continue
        seen.add(target)
        yield target, item.get("label", "").strip() or target, relation


def render_mentions(entry):
    links = []
    for target, label, relation in mentions(entry):
        prefix, cls = RELATIONSHIPS[relation]
        cls_attr = ' class="' + cls + '"' if cls else ""
        links.append("<p>" + prefix + ': <a' + cls_attr + ' href="'
                     + escape(target, quote=True) + '">' + escape(label) + "</a></p>")
    return '<div class="outgoing-webmentions">' + "".join(links) + "</div>" if links else ""


def post_url(entry):
    return BASE + "blog.html#" + quote(str(entry["id"]), safe="")


def article_url(entry):
    return urljoin(BASE, entry.get("url") or "/ethos/" + quote(entry["slug"], safe="") + ".html")


def outgoing_pairs(posts, articles):
    for entries, source_for in ((posts, post_url), (articles, article_url)):
        for entry in entries:
            if entry.get("sendWebmentions") is not True:
                continue
            source = source_for(entry)
            if urlsplit(source).hostname not in LOCAL_HOSTS:
                continue
            for target, _label, _relation in mentions(entry):
                yield source, target
