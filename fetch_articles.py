"""RSSから記事を集めて articles.json を作る（標準ライブラリのみ）。
FEEDS に1行足せば媒体を追加できます。URLはRSSでもサイトのページでもOK（RSSは自動で探します）。"""
import sys, json, re, html, time, urllib.request, urllib.error
import xml.etree.ElementTree as ET
from urllib.parse import urljoin
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

sys.stdout.reconfigure(line_buffering=True)  # ログを実行中にも表示する

# (表示名, URL, 区分, キーワードで絞るか)
FEEDS = [
    ("AXIS", "https://www.axismag.jp/feed", "国内", True),
    ("JDN", "https://www.japandesign.ne.jp/feed/", "国内", True),
    ("Dezeen", "https://www.dezeen.com/feed/", "海外", True),
    ("designboom", "https://www.designboom.com/feed/", "海外", True),
    # ("商店建築", "https://www.shotenkenchiku-plus.com/", "国内", True),  # RSSが商品一覧で題名・日付が空のため停止中
    ("TECTURE MAG", "https://mag.tecture.jp/product/", "国内", False),
    ("無印良品の家", "https://house.muji.com/life/", "国内", False),
    ("MAGIS", "https://journal.magisjapan.com/", "ブランド", False),
]
# タブの分類キーワード（記事の題名・概要・本文に含まれると、そのタブに入ります。複数のタブに入ることもあります）
TOPICS = {
    "furniture": ["furniture", "shelf", "shelving", "cabinet", "storage", "bed", "sideboard",
                  "家具", "ソファ", "収納", "棚", "ベッド", "キャビネット"],
    "chair": ["chair", "stool", "armchair", "bench", "椅子", "イス", "チェア", "スツール", "ベンチ"],
    "table": ["table", "desk", "テーブル", "デスク", "机"],
    "product": ["product", "industrial design", "appliance", "プロダクト", "製品", "家電"],
    "interior": ["interior", "lighting", "lamp", "rug", "インテリア", "内装", "照明", "ラグ", "カーテン"],
    "studio": ["studio", "design office", "atelier", "スタジオ", "事務所", "アトリエ"],
    "architecture": ["architect", "residential", "building", "pavilion", "建築", "住宅", "建物"],
    "newproduct": ["new product", "launch", "unveil", "debut", "introduces", "new collection",
                   "新製品", "新商品", "新作", "新発売", "発売"],
    # トレンド: 言葉のほか、ここ数年の西暦（2年前〜来年）でも拾う
    "trend": ["trend", "トレンド", "2024", "2025", "2026", "2027"],
}
# どのタブにも当たらなくても、デザイン全般の記事として取り込むための語
BROAD = ["design", "exhibition", "デザイン", "展示会", "展覧会"]
PER_FEED, TOTAL = 10, 60
UA = {"User-Agent": "Mozilla/5.0 (personal design reader)"}


def get(url):
    last = None
    for _ in range(2):  # 一時的な失敗に備えて2回まで試す
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15).read()
        except urllib.error.HTTPError as ex:
            if 400 <= ex.code < 500:  # 404などはやり直しても無駄
                raise
            last = ex
        except Exception as ex:
            last = ex
        time.sleep(2)
    raise last


def clean(t, n=90):
    t = html.unescape(re.sub(r"<[^>]+>", " ", t or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n] + "…"


def match(text, words):
    t = text.lower()
    for w in words:
        if w.isdigit():  # 西暦は、前後が数字でないときだけ一致
            if re.search(r"(?<![0-9])" + w + r"(?![0-9])", t):
                return True
        elif re.search(r"[a-z]", w):
            if re.search(r"\b" + re.escape(w), t):
                return True
        elif w in t:
            return True
    return False


def classify(blob):
    t = [k for k, words in TOPICS.items() if match(blob, words)]
    if ("chair" in t or "table" in t) and "furniture" not in t:
        t.append("furniture")  # チェアやテーブルは家具にも含める
    return t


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


def has_entries(root):
    return any(e.tag.split("}")[-1] in ("item", "entry") for e in root.iter())


def load_feed(url):
    """URLがRSSならそのまま、ページならRSSを探して読み込む。"""
    try:
        root = ET.fromstring(get(url))
        if has_entries(root):
            return root
    except Exception:
        pass
    cands = []
    try:
        h = get(url)[:300000].decode("utf-8", "ignore")
        for m in re.finditer(r'<link[^>]+(?:rss|atom)\+xml[^>]*>', h):
            hm = re.search(r'href=["\']([^"\']+)', m.group(0))
            if hm:
                cands.append(urljoin(url, html.unescape(hm.group(1))))
    except Exception:
        pass
    cands += [urljoin(url, p) for p in ("feed/", "/feed/", "rss", "/rss", "feed", "/feed")]
    for c in list(dict.fromkeys(cands))[:6]:
        try:
            root = ET.fromstring(get(c))
            if has_entries(root):
                print("   RSS発見:", c)
                return root
        except Exception:
            continue
    raise RuntimeError("RSSが見つかりません")


def read_feed(src, url, tag, use_filter):
    root = load_feed(url)
    rows = []
    for e in root.iter():
        if e.tag.split("}")[-1] not in ("item", "entry"):
            continue
        lc = child(e, "link")
        link = lc.get("href") if lc is not None and lc.get("href") else text(e, "link")
        if not link:  # linkが無い形式（guidやRDF形式）にも対応
            g = text(e, "guid", "id")
            link = g if g.startswith("http") else e.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about", "")
        title = clean(text(e, "title"), 120)
        if not link or not title:
            continue
        body = text(e, "encoded", "content") + " " + text(e, "description", "summary")
        blob = title + " " + clean(body, 600)
        topics = classify(blob)
        if use_filter and not (topics or match(blob, BROAD)):
            continue
        img = ""
        for c in e.iter():
            t = c.tag.split("}")[-1]
            if t in ("content", "thumbnail", "enclosure") and c.get("url"):
                if t == "thumbnail" or c.get("type", "image").startswith("image") or c.get("medium") == "image":
                    img = c.get("url")
                    break
        rows.append({
            "title": title, "url": link, "source": src, "tag": tag,
            "topics": topics,
            "date": parse_date(text(e, "pubDate", "published", "updated", "date")),
            "summary": clean(text(e, "description", "summary") or body),
            "image": img or first_img(body),
        })
    if not rows:  # 0件のときは原因調査用に中身を表示
        n = sum(1 for e in root.iter() if e.tag.split("}")[-1] in ("item", "entry"))
        print(f"   DEBUG {src}: 記事要素 {n}個。先頭の中身:")
        for e in root.iter():
            if e.tag.split("}")[-1] in ("item", "entry"):
                for c in e:
                    print("     ", c.tag.split("}")[-1], "=", (c.text or "").strip()[:60], dict(c.attrib) if c.attrib else "")
                break
    rows.sort(key=lambda r: r["date"], reverse=True)
    rows = rows[:PER_FEED]
    for r in rows:
        if not r["image"]:
            r["image"] = og_image(r["url"])
    return rows


def main():
    try:
        with open("articles.json", encoding="utf-8") as f:
            old = json.load(f).get("items", [])
    except Exception:
        old = []
    items = []
    for src, url, tag, use_filter in FEEDS:
        try:
            got = read_feed(src, url, tag, use_filter)
            print(f"OK   {src}: {len(got)}件")
            items += got
        except Exception as ex:
            print(f"FAIL {src}: {ex}")
            kept = []
            for r in old:
                if r.get("source") == src:
                    r = dict(r)
                    r["date"] = datetime.strptime(r["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    kept.append(r)
            if kept:
                print(f"   前回の{len(kept)}件を残します")
                items += kept
    if not items:
        raise SystemExit("記事を1件も取得できませんでした（articles.json は更新しません）")
    items.sort(key=lambda r: r["date"], reverse=True)
    for r in items:
        r["date"] = r["date"].strftime("%Y-%m-%d")
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "items": items[:TOTAL]}
    with open("articles.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


main()
