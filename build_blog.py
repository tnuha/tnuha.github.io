#!/bin/env python3
from datetime import date
from html import escape
from pathlib import Path
import re

import markdown

ROOT = Path(__file__).parent
POSTS_DIR = ROOT / "posts"
BLOG_DIR = ROOT / "blog"

def post_info(path):
    # Expected filename: YYYY-MM-DD-some-title.md
    match = re.match(r"(\d{4}-\d{2}-\d{2})-(.+)\.md$", path.name)
    if not match:
        raise ValueError(f"Use YYYY-MM-DD-title.md for post filenames: {path.name}")

    published = date.fromisoformat(match.group(1))
    source = path.read_text(encoding="utf-8")
    title_match = re.search(r"^#\s+(.+)$", source, re.MULTILINE)
    if not title_match:
        raise ValueError(f"Add a top-level '# Title' heading to {path.name}")

    title = title_match.group(1).strip()
    body = re.sub(r"^#\s+.+\n?", "", source, count=1)
    slug = match.group(2)
    return published, title, slug, body

def page(title, content):
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)} — tuna.science</title>
  <link href="../screen.css" rel="stylesheet">
  <link rel="shortcut icon" href="../favicon.ico" />
</head>
<body>
  <h2>$&gt; blog</h2>
  <nav class="blog-nav"><a href="../">home</a> | <a href="./">blog</a></nav>
  {content}
</body>
</html>
"""

def main():
    BLOG_DIR.mkdir(exist_ok=True)
    posts = sorted(
        (post_info(path) for path in POSTS_DIR.glob("*.md")),
        reverse=True,
        key=lambda item: item[0],
    )

    entries = []
    for published, title, slug, body in posts:
        html_body = markdown.markdown(
            body,
            extensions=["fenced_code", "tables"],
        )
        post_html = f"""<article class="blog-post">
  <h1>{escape(title)}</h1>
  <p class="blog-date">{published.isoformat()}</p>
  {html_body}
</article>"""
        (BLOG_DIR / f"{slug}.html").write_text(
            page(title, post_html), encoding="utf-8"
        )

        entries.append(
            f'<li><a href="{escape(slug)}.html">{escape(title)}</a> '
            f'<span class="blog-date">({published.isoformat()})</span></li>'
        )

    listing = "<h1>blog</h1>\n<ul class=\"blog-list\">\n"
    listing += "\n".join(entries) if entries else "<li>No posts yet.</li>"
    listing += "\n</ul>"
    (BLOG_DIR / "index.html").write_text(
        page("Blog", listing), encoding="utf-8"
    )

    # The stylesheet is one directory above each generated blog page.
    # Copy it so the relative ../screen.css link works.
    # (BLOG_DIR / "screen.css").write_text(
    #     (ROOT / "screen.css").read_text(encoding="utf-8"),
    #     encoding="utf-8",
    # )
    print(f"Built {len(posts)} post(s) in {BLOG_DIR}")

if __name__ == "__main__":
    main()

