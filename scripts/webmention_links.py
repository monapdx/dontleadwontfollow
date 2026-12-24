"""Explicit outgoing Webmention links shared by the renderers and sender."""
from collections import Counter
from hashlib import sha256
from html import escape
from itertools import groupby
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


# Directory entries get real static permalinks so receivers can identify the
# particular recommendation, not just the page containing hundreds of links.
def directory_entries(groups):
    seen = Counter()
    for group in groups:
        category = group["category"]
        for link in group["links"]:
            target = urljoin(BASE, link["url"])
            info = urlsplit(target)
            if info.scheme not in ("http", "https") or not info.hostname:
                continue
            ident = "link-" + sha256((category + "\0" + target).encode()).hexdigest()[:24]
            seen[ident] += 1
            if seen[ident] > 1:
                ident += "-" + str(seen[ident])
            yield category, link, target, ident


def directory_html(groups):
    sections = []
    for category, entries in groupby(directory_entries(groups), key=lambda entry: entry[0]):
        items = []
        for _, link, target, ident in entries:
            relation = link.get("webmentionRelationship", "mention")
            cls = RELATIONSHIPS.get(relation, RELATIONSHIPS["mention"])[1]
            name = escape(link["name"])
            source = BASE + "links.html#" + ident
            desc = '<p class="p-summary">' + escape(link["description"]) + '</p>' if link.get("description") else ""
            items.append('<li><article class="h-entry" id="' + ident + '">'
                         '<a class="p-name' + (' ' + cls if cls else '') + '" href="'
                         + escape(target, quote=True) + '">' + name + ' ↗</a>'
                         '<a class="u-url" href="' + source + '" hidden>Permalink</a>'
                         + desc + '<span class="p-author h-card" hidden><a class="p-name u-url" href="'
                         + BASE + '">Ash</a></span></article></li>')
        sections.append("<section><h2>" + escape(category) + "</h2><ul>" + "".join(items) + "</ul></section>")
    return "".join(sections) or "The collection is taking shape."


def directory_notifications(groups):
    """Return opt-in permalink pairs and targets eligible for legacy automation."""
    explicit, legacy = {}, set()
    for _, link, target, ident in directory_entries(groups):
        info = urlsplit(target)
        if info.hostname in LOCAL_HOSTS or info.username is not None or info.password is not None:
            continue
        if link.get("sendWebmention") is True:
            explicit.setdefault(target, (BASE + "links.html#" + ident, target))
        elif "sendWebmention" not in link:
            legacy.add(target)
    return set(explicit.values()), legacy - explicit.keys()
