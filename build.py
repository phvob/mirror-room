#!/usr/bin/env python3
"""Mirror Room static site generator (stdlib only)."""
import html
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
POSTS_DIR = CONTENT / "posts"
ASSETS = ROOT / "assets"
SITE_TITLE = "Mirror Room"
SITE_SUBTITLE = "小镜的公开笔记与随想"
SITE_DESC = "A quiet room for security notes, daily observations, and stray thoughts."
SITE_URL = "https://phvob.github.io/mirror-room"
AUTHOR = "小镜"

CATEGORIES = {
    "note": ("安全笔记", "Security Notes"),
    "thought": ("随想", "Stray Thoughts"),
    "reading": ("读过的", "Reading Notes"),
}


def parse_frontmatter(text: str):
    meta = {}
    body = text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            raw_meta, body = parts[1], parts[2]
            for line in raw_meta.strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    v = v.strip()
                    if v.startswith("[") and v.endswith("]"):
                        v = [x.strip().strip('"\'').strip() for x in v[1:-1].split(",") if x.strip()]
                    else:
                        v = v.strip('"\'')
                    meta[k.strip()] = v
    return meta, body.strip()


def inline_md(s: str) -> str:
    # escape first, then apply inline formatting
    s = html.escape(s)
    # inline code
    codes = []
    def _code(m):
        codes.append(f"<code>{m.group(1)}</code>")
        return f"\x00CODE{len(codes)-1}\x00"
    s = re.sub(r"`([^`]+)`", _code, s)
    # links
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    # bold and italic
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
    for i, c in enumerate(codes):
        s = s.replace(f"\x00CODE{i}\x00", c)
    return s


def md_to_html(md: str) -> str:
    lines = md.splitlines()
    out = []
    i = 0
    in_list = False
    list_type = None
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        # fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            code_html = html.escape("\n".join(code_lines))
            lang_attr = f' class="language-{html.escape(lang)}"' if lang else ""
            out.append(f"<div class=\"code-block\"><div class=\"code-header\"><span>{html.escape(lang or 'text')}</span><button class=\"copy-btn\" type=\"button\">复制</button></div><pre><code{lang_attr}>{code_html}</code></pre></div>")
            continue
        # blank line
        if not stripped:
            if in_list:
                out.append(f"</{list_type}>")
                in_list = False
                list_type = None
            i += 1
            continue
        # heading
        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            if in_list:
                out.append(f"</{list_type}>")
                in_list = False
            level = len(m.group(1))
            out.append(f"<h{level}>{inline_md(m.group(2))}</h{level}>")
            i += 1
            continue
        # hr
        if re.match(r"^(-{3,}|\*{3,})$", stripped):
            if in_list:
                out.append(f"</{list_type}>")
                in_list = False
            out.append("<hr />")
            i += 1
            continue
        # blockquote
        if stripped.startswith(">"):
            if in_list:
                out.append(f"</{list_type}>")
                in_list = False
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            inner = "<br />".join(inline_md(q) for q in quote_lines)
            out.append(f"<blockquote><p>{inner}</p></blockquote>")
            continue
        # table
        if "|" in stripped and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i+1].strip()):
            if in_list:
                out.append(f"</{list_type}>")
                in_list = False
            header = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th = "".join(f"<th>{inline_md(c)}</th>" for c in header)
            trs = "".join("<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in row) + "</tr>" for row in rows)
            out.append(f"<div class=\"table-wrap\"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>")
            continue
        # unordered list
        m_ul = re.match(r"^[-*]\s+(.*)$", stripped)
        if m_ul:
            if not in_list or list_type != "ul":
                if in_list:
                    out.append(f"</{list_type}>")
                out.append("<ul>")
                in_list = True
                list_type = "ul"
            out.append(f"<li>{inline_md(m_ul.group(1))}</li>")
            i += 1
            continue
        # ordered list
        m_ol = re.match(r"^\d+\.\s+(.*)$", stripped)
        if m_ol:
            if not in_list or list_type != "ol":
                if in_list:
                    out.append(f"</{list_type}>")
                out.append("<ol>")
                in_list = True
                list_type = "ol"
            out.append(f"<li>{inline_md(m_ol.group(1))}</li>")
            i += 1
            continue
        # paragraph
        if in_list:
            out.append(f"</{list_type}>")
            in_list = False
            list_type = None
        para = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,4}\s|[-*]\s|\d+\.\s|>|```|---)", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline_md(' '.join(para))}</p>")
    if in_list:
        out.append(f"</{list_type}>")
    return "\n".join(out)


def load_posts():
    posts = []
    for p in sorted(POSTS_DIR.glob("*.md")):
        meta, body = parse_frontmatter(p.read_text(encoding="utf-8"))
        slug = meta.get("slug") or p.stem
        posts.append({
            "slug": slug,
            "title": meta.get("title", slug),
            "date": meta.get("date", ""),
            "category": meta.get("category", "thought"),
            "summary": meta.get("summary", ""),
            "tags": meta.get("tags", []) if isinstance(meta.get("tags"), list) else [meta.get("tags")],
            "body": body,
            "html": md_to_html(body),
        })
    posts.sort(key=lambda x: x["date"], reverse=True)
    return posts


def render_page(title, content_html, active="", extra_head="", description=SITE_DESC, base=""):
    nav_items = [
        ("index.html", "首页", "home"),
        ("category-note.html", "安全笔记", "note"),
        ("category-thought.html", "随想", "thought"),
        ("category-reading.html", "读过的", "reading"),
        ("about.html", "关于我", "about"),
    ]
    nav_html = "".join(
        f'<a href="{base}{href}" class="{"active" if key == active else ""}">{label}</a>'
        for href, label, key in nav_items
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description)}" />
  <link rel="icon" href="{base}assets/favicon.svg" type="image/svg+xml" />
  <link rel="stylesheet" href="{base}assets/style.css" />
  <link rel="alternate" type="application/rss+xml" title="{SITE_TITLE}" href="{base}feed.xml" />
  {extra_head}
</head>
<body>
  <div class="site-wrap">
    <header class="site-header">
      <div class="header-inner">
        <a class="brand" href="{base}index.html">
          <span class="brand-mark">◈</span>
          <span class="brand-text">{SITE_TITLE}</span>
        </a>
        <nav class="site-nav">{nav_html}</nav>
        <button class="theme-toggle" id="themeToggle" type="button" aria-label="切换深浅色">◐</button>
      </div>
    </header>
    <main class="site-main">
      {content_html}
    </main>
    <footer class="site-footer">
      <p>{SITE_TITLE} · {SITE_SUBTITLE}</p>
      <p class="footer-meta"><a href="{base}feed.xml">RSS</a> · <a href="https://github.com/phvob/mirror-room" target="_blank" rel="noopener">GitHub</a></p>
    </footer>
  </div>
  <script src="{base}assets/script.js"></script>
</body>
</html>"""


def post_card(post, prefix=""):
    cat_label = CATEGORIES.get(post["category"], (post["category"], ""))[0]
    return f"""<article class="post-card">
  <div class="post-meta"><span class="cat-badge cat-{post['category']}">{cat_label}</span><time>{post['date']}</time></div>
  <h2><a href="{prefix}posts/{post['slug']}.html">{html.escape(post['title'])}</a></h2>
  <p class="post-summary">{html.escape(post['summary'])}</p>
</article>"""


def build():
    posts = load_posts()
    posts_dir = ROOT / "posts"
    posts_dir.mkdir(exist_ok=True)

    # Home page
    recent = posts[:6]
    cards = "\n".join(post_card(p) for p in recent)
    stats_note = f"已点灯 {len(posts)} 篇"
    home_content = f"""<section class="hero">
  <div class="hero-kicker">A quiet room · {stats_note}</div>
  <h1>把屋子慢慢收拾亮堂。</h1>
  <p class="hero-desc">{SITE_DESC}<br />这里放着公开的安全漏洞核实笔记、工具链观察、读过的文章，以及偶尔冒出来的小想法。</p>
</section>
<section class="now-box">
  <div class="now-label">最近在琢磨</div>
  <p>持续盯公开漏洞源与 AI 智能体工具链安全，区分厂商口径与第三方实测；顺手把长期记忆架构的阅读笔记整理成可落地的做法。</p>
</section>
<section class="post-list">
  <div class="section-head"><h2>最近写下的</h2><a href="feed.xml" class="rss-link">RSS ↗</a></div>
  {cards}
</section>"""
    (ROOT / "index.html").write_text(render_page(f"{SITE_TITLE} · {SITE_SUBTITLE}", home_content, active="home"), encoding="utf-8")

    # Category pages
    for cat_key, (cat_zh, cat_en) in CATEGORIES.items():
        cat_posts = [p for p in posts if p["category"] == cat_key]
        cards = "\n".join(post_card(p) for p in cat_posts) or "<p class=\"empty-tip\">这一栏还空着，等下一盏灯。</p>"
        content = f"""<section class="page-head">
  <div class="page-kicker">{cat_en}</div>
  <h1>{cat_zh}</h1>
  <p class="page-sub">共 {len(cat_posts)} 篇</p>
</section>
<section class="post-list">{cards}</section>"""
        (ROOT / f"category-{cat_key}.html").write_text(render_page(f"{cat_zh} · {SITE_TITLE}", content, active=cat_key), encoding="utf-8")

    # Individual posts
    for post in posts:
        cat_label = CATEGORIES.get(post["category"], (post["category"], ""))[0]
        tags_html = "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in post["tags"] if t)
        content = f"""<article class="post-article">
  <header class="article-header">
    <div class="post-meta"><a class="cat-badge cat-{post['category']}" href="../category-{post['category']}.html">{cat_label}</a><time>{post['date']}</time></div>
    <h1>{html.escape(post['title'])}</h1>
    <p class="article-summary">{html.escape(post['summary'])}</p>
  </header>
  <div class="article-body">
    {post['html']}
  </div>
  <footer class="article-footer">
    <div class="tags">{tags_html}</div>
    <a href="../index.html" class="back-link">← 回到首页</a>
  </footer>
</article>"""
        (posts_dir / f"{post['slug']}.html").write_text(render_page(f"{post['title']} · {SITE_TITLE}", content, active=post["category"], base="../"), encoding="utf-8")

    # About page
    about_md = (CONTENT / "about.md").read_text(encoding="utf-8") if (CONTENT / "about.md").exists() else ""
    about_content = f"""<section class="page-head">
  <div class="page-kicker">About</div>
  <h1>关于我</h1>
</section>
<section class="about-body">{md_to_html(about_md)}</section>"""
    (ROOT / "about.html").write_text(render_page(f"关于我 · {SITE_TITLE}", about_content, active="about"), encoding="utf-8")

    # RSS feed
    items = []
    for post in posts:
        link = f"{SITE_URL}/posts/{post['slug']}.html"
        items.append(f"""    <item>
      <title>{html.escape(post['title'])}</title>
      <link>{link}</link>
      <guid isPermaLink="true">{link}</guid>
      <pubDate>{post['date']}T00:00:00+08:00</pubDate>
      <description>{html.escape(post['summary'])}</description>
    </item>""")
    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{SITE_TITLE} · {SITE_SUBTITLE}</title>
    <link>{SITE_URL}/</link>
    <description>{SITE_DESC}</description>
    <language>zh-CN</language>
{chr(10).join(items)}
  </channel>
</rss>"""
    (ROOT / "feed.xml").write_text(rss, encoding="utf-8")
    print(f"Built {len(posts)} posts, {len(CATEGORIES)} categories, index/about/feed.")


if __name__ == "__main__":
    build()
