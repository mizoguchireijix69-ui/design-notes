"""RSSから記事を集めて articles.json を作る（標準ライブラリのみ）。
FEEDS を書き換えれば、読みたいメディアを増減できます。"""
import json, re, html, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

FEEDS = [  # (表示名, RSSのURL, 区分)
    ("AXIS", "https://www.axismag.jp/feed", "国内"),
    ("JDN", "https://www.japandesign.ne.jp/feed/", "国内"),
    ("Dezeen", "https://www.dezeen.com/feed/", "海外"),
    ("designboom", "https://www.designboom.com/feed/", "海外"),
]
PER_FEED, TOTAL = 8, 48
UA = {"User-Agent": "Mozilla/5.0 (personal design reader)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=20).read()


def clean(t, n=90):
    t = html.unescape(re.sub(r"<[^>]+>", " ", t or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n] + "…"


def first_img(t):
    m = re.search(r'<img[^>]+src=["\']([^"\']+)', t or "")
    return html.unescape(m.group(1)) if m else ""


def og_image(url):
    try:
        h = get(url)[:300000].decode("utf-8", "ignore")
        m = (re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', h)
             or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', h))
        return html.unescape(m.group(1)) if m else ""
    except Exception:
        return ""


def parse_date(s):
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat((s or "").replace("Z", "+00:00"))
        except Exception:
            return datetime.now(timezone.utc)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def child(e, *names):
    for c in e:
        if c.tag.split("}")[-1] in names:
            return c
    return None


def text(e, *names):
    c = child(e, *names)
    return (c.text or "").strip() if c is not None else ""


def read_feed(src, url, tag):
    root = ET.fromstring(get(url))
    rows = []
    for e in root.iter():
        if e.tag.split("}")[-1] not in ("item", "entry"):
            continue
        lc = child(e, "link")
        link = (lc.get("href") if lc is not None and lc.get("href") else text(e, "link"))
        title = clean(text(e, "title"), 120)
        if not link or not title:
            continue
        body = text(e, "encoded", "content") + " " + text(e, "description", "summary")
        img = ""
        for c in e.iter():
            t = c.tag.split("}")[-1]
            if t in ("content", "thumbnail", "enclosure") and c.get("url"):
                if t == "thumbnail" or c.get("type", "image").startswith("image") or c.get("medium") == "image":
                    img = c.get("url")
                    break
        rows.append({
            "title": title, "url": link, "source": src, "tag": tag,
            "date": parse_date(text(e, "pubDate", "published", "updated", "date")),
            "summary": clean(text(e, "description", "summary") or body),
            "image": img or first_img(body),
        })
    rows.sort(key=lambda r: r["date"], reverse=True)
    rows = rows[:PER_FEED]
    for r in rows:
        if not r["image"]:
            r["image"] = og_image(r["url"])
    return rows


def main():
    items = []
    for src, url, tag in FEEDS:
        try:
            got = read_feed(src, url, tag)
            print(f"OK   {src}: {len(got)}件")
            items += got
        except Exception as ex:
            print(f"FAIL {src}: {ex}")
    if not items:
        raise SystemExit("記事を1件も取得できませんでした（articles.json は更新しません）")
    items.sort(key=lambda r: r["date"], reverse=True)
    for r in items:
        r["date"] = r["date"].strftime("%Y-%m-%d")
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "items": items[:TOTAL]}
    with open("articles.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


main()
