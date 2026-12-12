#!/usr/bin/env python3
"""Rebuild the post title lists on madcodger.com.

Run from the repo root after adding a post to a section listing:
    python3 _tools/update_indexes.py

The section listing pages (the postitem entries, newest first) are the
source of truth. This script regenerates:
  - the "All posts in this section" title box on each section page
  - the "Latest posts" strip on the homepage (2 newest per section)
  - the /all-posts/ page
  - the "All Posts" link in every page's nav (added once if missing)
Topic groups come from _tools/topics.json. Safe to run repeatedly.
"""
import json, re, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SECTIONS = [
    ("living-off-grid", "Living Off Grid"),
    ("growing-building", "Growing + Building"),
    ("opinions-rants", "Opinions + Rants"),
]
LATEST_PER_SECTION = 2
POST_RE = re.compile(r'<div class="postitem">.*?<h3><a href="([^"]+)">(.*?)</a></h3>', re.S)


def read_posts(slug):
    html = (ROOT / slug / "index.html").read_text()
    return [(href, title.strip()) for href, title in POST_RE.findall(html)]


def grouped(slug, posts, topics):
    groups = topics.get(slug) or []
    if not groups:
        return [(None, posts)]
    by_slug = {h.rstrip("/").split("/")[-1]: (h, t) for h, t in posts}
    out, used = [], set()
    for name, slugs in groups:
        items = [by_slug[s] for s in slugs if s in by_slug]
        used.update(s for s in slugs if s in by_slug)
        if items:
            out.append((name, items))
    rest = [(h, t) for h, t in posts if h.rstrip("/").split("/")[-1] not in used]
    if rest:
        out.append(("Other posts", rest))
    return out


def list_html(groups, heading_tag="h4"):
    parts = []
    for name, items in groups:
        if name:
            parts.append(f"<{heading_tag}>{name}</{heading_tag}>")
        parts.append("<ul>" + "".join(f'<li><a href="{h}">{t}</a></li>' for h, t in items) + "</ul>")
    return "\n".join(parts)


def replace_block(html, marker, block, anchor_re, where="after"):
    begin, end = f"<!-- BEGIN:{marker} -->", f"<!-- END:{marker} -->"
    full = f"{begin}\n{block}\n{end}"
    if begin in html:
        return re.sub(re.escape(begin) + r".*?" + re.escape(end), lambda m: full, html, flags=re.S)
    m = re.search(anchor_re, html, re.S)
    if not m:
        raise SystemExit(f"anchor not found for {marker}")
    i = m.end() if where == "after" else m.start()
    return html[:i] + "\n" + full + "\n" + html[i:]


def nav_link(html):
    if '">All Posts</a>' in html:
        return html
    return re.sub(r'(<a href="/opinions-rants/?"[^>]*>Opinions \+ Rants</a>)',
                  r'\1<a href="/all-posts/">All Posts</a>', html, count=1)


def main():
    topics = json.loads((ROOT / "_tools/topics.json").read_text())
    data = {slug: read_posts(slug) for slug, _ in SECTIONS}

    # Section pages
    for slug, name in SECTIONS:
        p = ROOT / slug / "index.html"
        html = p.read_text()
        posts = data[slug]
        block = (f'<nav class="titlelist" aria-label="All posts in {name}">\n'
                 f'<h3>All {len(posts)} posts in this section</h3>\n'
                 f'{list_html(grouped(slug, posts, topics))}\n'
                 f'<p class="titlelist-note">Pictures and summaries are below, newest first. '
                 f'<a href="/all-posts/">See every post on the site</a></p>\n</nav>')
        anchor = r'<div class="pinned">.*?</div>' if 'class="pinned"' in html else r"<h1>.*?</h1>"
        p.write_text(replace_block(html, "titlelist", block, anchor))

    # Homepage strip
    p = ROOT / "index.html"
    html = p.read_text()
    cols = []
    for slug, name in SECTIONS:
        items = data[slug][:LATEST_PER_SECTION]
        lis = "".join(f'<li><a href="{h}">{t}</a></li>' for h, t in items)
        cols.append(f'<div class="latest-col"><h3><a href="/{slug}/">{name}</a></h3><ul>{lis}</ul></div>')
    block = ('<section class="latest" aria-label="Latest posts">\n<h2>Latest posts</h2>\n'
             f'<div class="latest-cols">{"".join(cols)}</div>\n'
             '<p class="latest-all"><a href="/all-posts/">See every post, by section and topic</a></p>\n</section>')
    html = replace_block(html, "latest", block, r"<h2>My Blogs</h2>", where="before")
    p.write_text(html)

    # All Posts page
    tmpl = (ROOT / "opinions-rants/index.html").read_text()
    head = tmpl.split("<main", 1)[0]
    head = re.sub(r"<title>.*?</title>", "<title>All Posts — Madcodger</title>", head)
    foot = '<footer class="sitefoot">' + tmpl.split('<footer class="sitefoot">', 1)[1]
    total = sum(len(v) for v in data.values())
    body = [f'<main class="listing allposts">\n<h1>All Posts</h1>\n'
            f'<p class="allposts-intro">Every post on the site ({total} so far), by section and topic, newest first within each group.</p>']
    for slug, name in SECTIONS:
        body.append(f'<section class="titlelist">\n<h2><a href="/{slug}/">{name}</a></h2>\n'
                    f'{list_html(grouped(slug, data[slug], topics), "h3")}\n</section>')
    body.append("</main>\n")
    out = ROOT / "all-posts/index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(nav_link(head) + "\n".join(body) + foot)

    # Nav link on every page
    for f in ROOT.rglob("index.html"):
        if ".git" in f.parts:
            continue
        h = f.read_text()
        h2 = nav_link(h)
        if h2 != h:
            f.write_text(h2)
    print(f"Updated: {total} posts across {len(SECTIONS)} sections")


if __name__ == "__main__":
    main()
