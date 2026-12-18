# -*- coding: utf-8 -*-
"""
בונה את האתר לפרסום. רץ אוטומטית ב־GitHub בכל העלאה (ראו .github/workflows/pages.yml).

מה הוא עושה:
1. מעתיק את כל קבצי האתר לתיקייה _site
2. יוצר עמוד לכל פוסט: _site/post/<מזהה>.html (נפתח בכתובת /post/<מזהה>)
   עם כותרת ותיאור משלו לתצוגה המקדימה בוואטסאפ/פייסבוק, והטקסט המלא בשביל גוגל
3. יוצר 404.html (עמוד ״הפוסט לא נמצא״), sitemap.xml ו־robots.txt

אם יש בעיה בקובץ הפוסטים (למשל שני פוסטים עם אותו מזהה) הבנייה נעצרת,
והאתר החי נשאר כמו שהוא עד שמתקנים.
"""
import html, json, os, re, shutil, sys

SITE = "https://mayalee.co.il"
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "_site")
SKIP = {".git", ".github", "_site", "build.py", "README.md", "__pycache__"}
ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
INVISIBLE = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")


def fail(msg):
    sys.exit("שגיאה בבנייה: " + msg)


def clean(text):
    return INVISIBLE.sub("", text or "")


def shorten(text, limit):
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[: limit + 1]
    sp = cut.rfind(" ")
    cut = cut[:sp] if sp > limit * 0.5 else text[:limit]
    return re.sub(r"[\s,.\-–:;]+$", "", cut) + "…"


def title_and_desc(text):
    lines = [l.strip() for l in clean(text).split("\n") if l.strip()]
    if not lines:
        return "פוסט של מאיה לי לוי", "מתוך ארכיון הדעות הגדול של מאיה לי לוי"
    title = shorten(lines[0], 70)
    rest = " ".join(lines[1:]) if len(lines[0]) <= 70 else " ".join(lines)
    rest = re.sub(r"\s+", " ", rest)
    desc = shorten(rest, 180) if rest else "מתוך ארכיון הדעות הגדול של מאיה לי לוי"
    return title, desc


def heb_date(d):
    months = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט",
              "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
    y, m, day = d.split("-")
    return f"{int(day)} ב{months[int(m) - 1]} {y}"


def sub_once(pattern, repl, s, name):
    new, n = re.subn(pattern, lambda _m: repl, s, count=1, flags=re.S)
    if n != 1:
        fail(f"לא מצאתי את {name} ב־index.html")
    return new


def set_meta(s, attr, key, value):
    return sub_once(r'<meta %s="%s" content="[^"]*">' % (attr, re.escape(key)),
                    '<meta %s="%s" content="%s">' % (attr, key, html.escape(value, quote=True)),
                    s, key)


def page(base, *, title, desc, url, seo_html, extra_head="", og_type=None, og_title=None):
    s = sub_once(r"<title>.*?</title>", "<title>%s</title>" % html.escape(title), base, "title")
    s = set_meta(s, "name", "description", desc)
    s = set_meta(s, "property", "og:title", og_title or title)
    s = set_meta(s, "property", "og:description", desc)
    s = set_meta(s, "property", "og:url", url)
    s = set_meta(s, "name", "twitter:title", og_title or title)
    s = set_meta(s, "name", "twitter:description", desc)
    if og_type:
        s = set_meta(s, "property", "og:type", og_type)
    s = sub_once(r'<link rel="canonical" href="[^"]*">',
                 '<link rel="canonical" href="%s">' % html.escape(url, quote=True), s, "canonical")
    if extra_head:
        s = s.replace("</head>", extra_head + "\n</head>", 1)
    s = sub_once(r'<div class="seo-text">.*?\n  </div>\n</div>',
                 '<div class="seo-text">\n%s\n  </div>\n</div>' % seo_html, s, "seo-text")
    return s


def main():
    base = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    try:
        data = json.load(open(os.path.join(ROOT, "posts.json"), encoding="utf-8"))
    except ValueError as e:
        fail("קובץ posts.json לא תקין: %s" % e)
    posts = data.get("posts")
    if not isinstance(posts, list) or not posts:
        fail("אין פוסטים בקובץ posts.json")

    seen = set()
    for p in posts:
        pid = p.get("id", "")
        if not ID_RE.match(pid):
            fail("מזהה פוסט לא תקין: %r" % pid)
        if pid in seen:
            fail("המזהה %s מופיע פעמיים" % pid)
        seen.add(pid)
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", p.get("date", "")):
            fail("תאריך לא תקין בפוסט %s" % pid)

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    for name in os.listdir(ROOT):
        if name in SKIP or name.startswith("."):
            continue
        src = os.path.join(ROOT, name)
        (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, os.path.join(OUT, name))

    # עמוד לכל פוסט
    for p in posts:
        pid, date = p["id"], p["date"]
        url = "%s/post/%s" % (SITE, pid)
        title, desc = title_and_desc(p.get("text", ""))
        paras = [x.strip() for x in re.split(r"\n\s*\n", clean(p.get("text", ""))) if x.strip()]
        body = "\n".join("    <p>%s</p>" % html.escape(x).replace("\n", "<br>") for x in paras)
        tags = ", ".join(html.escape(t) for t in p.get("tags") or [])
        seo = ("    <article>\n    <h1>%s</h1>\n    <p><time datetime=\"%s\">%s</time> · מאיה לי לוי%s</p>\n%s\n    </article>\n"
               "    <p><a href=\"/#archive\">לכל הפוסטים בארכיון הדעות הגדול</a> · <a href=\"/\">לעמוד הבית</a></p>") % (
            html.escape(title), date, heb_date(date), (" · " + tags) if tags else "", body)
        ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": title,
              "description": desc, "datePublished": date, "inLanguage": "he", "url": url,
              "mainEntityOfPage": url, "image": SITE + "/og-image.jpg",
              "author": {"@id": SITE + "/#maya"}, "keywords": p.get("tags") or []}
        extra = ('<meta property="article:published_time" content="%s">\n'
                 '<script type="application/ld+json">%s</script>') % (
            date, json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"))
        out = page(base, title="%s ▪️ מאיה לי לוי" % title, og_title=title, desc=desc, url=url,
                   seo_html=seo, extra_head=extra, og_type="article")
        # post/<מזהה>.html נפתח ב־GitHub Pages בכתובת /post/<מזהה> (בלי הפניה ובלי לוכסן בסוף)
        os.makedirs(os.path.join(OUT, "post"), exist_ok=True)
        open(os.path.join(OUT, "post", pid + ".html"), "w", encoding="utf-8").write(out)

    # עמוד ״לא נמצא״
    nf = page(base, title="מאיה לי לוי ▪️ הפוסט לא נמצא", desc="אופס. הדף הזה לא פה.",
              url=SITE + "/", extra_head='<meta name="robots" content="noindex">',
              seo_html='    <h1>אופס. הדף הזה לא פה</h1>\n    <p><a href="/#archive">לארכיון הדעות הגדול</a></p>')
    open(os.path.join(OUT, "404.html"), "w", encoding="utf-8").write(nf)

    # מפת אתר לגוגל
    latest = max(p["date"] for p in posts)
    rows = ["  <url><loc>%s/</loc><lastmod>%s</lastmod></url>" % (SITE, latest)]
    for p in sorted(posts, key=lambda x: x["date"], reverse=True):
        rows.append("  <url><loc>%s/post/%s</loc><lastmod>%s</lastmod></url>" % (SITE, p["id"], p["date"]))
    open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n")
    open(os.path.join(OUT, "robots.txt"), "w", encoding="utf-8").write(
        "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE)

    print("נבנו %d עמודי פוסטים, 404.html, sitemap.xml ו־robots.txt" % len(posts))


if __name__ == "__main__":
    main()
