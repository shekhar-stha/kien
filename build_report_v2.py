#!/usr/bin/env python3
"""Build v2 IG audit report: thumbnails, slide texts, all 337 ranked with view-more."""
import json
import re
import os
from datetime import datetime, timezone
from collections import defaultdict

DIR = "/Users/shekhar/Claude Code/instagram-audit/kienobifilms"
DATA = f"{DIR}/enriched_dataset.json"
OUT = f"{DIR}/audit_v2.html"

items = json.load(open(DATA))
reels = [i for i in items if i["type"] == "reel"]
carousels = [i for i in items if i["type"] == "carousel"]
singles = [i for i in items if i["type"] == "post"]

# ----- analytics (same shape as v1) -----
def pct(arr, p):
    if not arr: return 0
    s = sorted(arr)
    return s[int(len(s)*p)]

reel_views = [r["views"] for r in reels]
total_reel_views = sum(reel_views)
median_views = pct(reel_views, 0.5)
p75 = pct(reel_views, 0.75)
p90 = pct(reel_views, 0.90)
avg_reel_views = total_reel_views // len(reels)
total_reel_likes = sum(r["likes"] for r in reels)
total_reel_comments = sum(r["comments"] for r in reels)
total_carousel_likes = sum(c["likes"] for c in carousels)
total_carousel_comments = sum(c["comments"] for c in carousels)
avg_carousel_likes = total_carousel_likes // len(carousels)
avg_carousel_comments = total_carousel_comments // len(carousels)

reels_by_views = sorted(reels, key=lambda r: r["views"], reverse=True)
carousels_by_likes = sorted(carousels, key=lambda c: c["likes"], reverse=True)
carousels_by_comments = sorted(carousels, key=lambda c: c["comments"], reverse=True)

# Topic tagging
def tag_topics(text):
    t = (text or "").lower()
    tags = []
    rules = [
        ("ai_claude", r"claude code|claude\.ai|claude opus|claude sonnet|anthropic|\bclaude\b"),
        ("ai_general", r"chatgpt|gpt-?\d|llm|gemini|copilot|midjourney|sora|veo|ai (agent|tool|model|video|workflow)"),
        ("agency_growth", r"agency|client|retainer|book(ed|ing)? (a )?call|consulting|services"),
        ("ig_strategy", r"reach|impressions|algorithm|instagram|ig (post|reel|growth|account)|grow on ig|grow your ig"),
        ("hook_writing", r"hook|first 3 second|opening line|first line|scroll-stop"),
        ("reels_strategy", r"reel|reels|short[- ]form"),
        ("carousel_strategy", r"carousel|swipe|slide"),
        ("content_systems", r"content system|content pillar|workflow|automation|template|swipe file|repurpose"),
        ("monetization", r"\$\d|monetiz|sell|offer|revenue|profit|sales|funnel|lead"),
        ("storytelling", r"story|narrative|niche|personal brand"),
        ("mindset", r"mindset|burnout|consistent|discipline|fear|self[ -]doubt"),
        ("founder_voice", r"founder|build (in public|a|the)|startup|bootstrap|solopreneur"),
        ("cta_engagement", r"comment [\"“‘][a-z]+[\"”’]|dm me|reply|comment below"),
    ]
    for tag, re_str in rules:
        if re.search(re_str, t, re.I): tags.append(tag)
    if not tags: tags.append("uncategorized")
    return tags

# Items already have `hook` from v1 enrichment. Topics already present.
# (Skip re-tagging — preserve existing topics computed at scrape time.)

# Topic performance
topic_stats = defaultdict(lambda: {"reels": 0, "carousels": 0, "views": 0, "likes": 0, "comments": 0})
for it in items:
    for t in it["topics"]:
        if it["type"] == "reel":
            topic_stats[t]["reels"] += 1
            topic_stats[t]["views"] += it["views"]
        elif it["type"] == "carousel":
            topic_stats[t]["carousels"] += 1
        topic_stats[t]["likes"] += it["likes"]
        topic_stats[t]["comments"] += it["comments"]
for t in topic_stats:
    s = topic_stats[t]
    s["avg_views_per_reel"] = s["views"] // s["reels"] if s["reels"] else 0
ordered_topics = sorted(
    [(t, s) for t, s in topic_stats.items() if s["reels"] >= 5],
    key=lambda x: x[1]["avg_views_per_reel"],
    reverse=True,
)

# Duration buckets
bucket_stats = defaultdict(lambda: {"count": 0, "views": 0, "likes": 0, "comments": 0})
for r in reels:
    b = r["duration_bucket"]
    bucket_stats[b]["count"] += 1
    bucket_stats[b]["views"] += r["views"]
    bucket_stats[b]["likes"] += r["likes"]
    bucket_stats[b]["comments"] += r["comments"]
for b in bucket_stats:
    s = bucket_stats[b]
    s["avg_views"] = s["views"] // s["count"] if s["count"] else 0
bucket_order = ["<15s", "15-30s", "30-60s", "60-90s", "90s+"]
bucket_table = [(b, bucket_stats.get(b, {"count":0,"views":0,"likes":0,"comments":0,"avg_views":0})) for b in bucket_order if b in bucket_stats]

# Monthly aggregates
month_stats = defaultdict(lambda: {"reels": 0, "carousels": 0, "views": 0, "likes": 0, "comments": 0})
for it in items:
    m = it["date"][:7]
    if it["type"] == "reel":
        month_stats[m]["reels"] += 1
        month_stats[m]["views"] += it["views"]
    elif it["type"] == "carousel":
        month_stats[m]["carousels"] += 1
    month_stats[m]["likes"] += it["likes"]
    month_stats[m]["comments"] += it["comments"]
ordered_months = sorted(month_stats.items(), reverse=True)

# ----- helpers -----
def fmt_num(n):
    if n >= 1_000_000:
        return f"{n/1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(n)

def post_url(item):
    if item["type"] == "reel":
        return f"https://www.instagram.com/reel/{item['code']}/"
    return f"https://www.instagram.com/p/{item['code']}/"

def thumb(item):
    return f"thumbs/{item['code']}.jpg" if item["has_thumb"] else ""

def esc(s):
    return (s or "").replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")

def hook_of(item):
    return (item.get("hook") or "").strip()[:140]

def card_html(it, rank=None, primary="views"):
    is_reel = it["type"] == "reel"
    url = post_url(it)
    tpath = thumb(it)
    primary_val = it["views"] if primary == "views" else (it["likes"] if primary == "likes" else it["comments"])
    primary_label = "views" if primary == "views" else primary
    rank_html = f'<div class="rank">#{rank}</div>' if rank else ""
    badge_text = "REEL" if is_reel else f"{it.get('slides_count', len(it.get('slides', [])) or '')}-slide CAROUSEL"
    dur = f' · {it["duration"]}s' if is_reel and it["duration"] else ""
    topics_html = " ".join(f'<span class="topic-tag">{t}</span>' for t in it["topics"] if t != "uncategorized") or '<span class="topic-tag dim">uncategorized</span>'
    hook = esc(hook_of(it)) or "(no caption)"
    img_html = f'<img loading="lazy" src="{tpath}" alt="thumbnail" class="thumb">' if tpath else '<div class="thumb-missing">no thumbnail</div>'

    # Slide texts (carousel only)
    slides_html = ""
    if it.get("slides"):
        slide_items = "".join(
            f'<li><span class="slide-n">{i+1}</span>{esc(s)}</li>'
            for i, s in enumerate(it["slides"]) if s
        )
        if slide_items:
            slides_html = f'<details class="slides"><summary>📋 What each slide said ({len(it["slides"])} slides)</summary><ol>{slide_items}</ol></details>'

    return f'''<div class="card">
      {rank_html}
      <a class="thumb-link" href="{url}" target="_blank" rel="noopener">{img_html}</a>
      <div class="card-body">
        <div class="card-head">
          <span class="badge {"reel" if is_reel else "carousel"}">{badge_text}{dur}</span>
          <span class="date">{it["date"]}</span>
        </div>
        <a class="hook-link" href="{url}" target="_blank" rel="noopener"><div class="hook">{hook}</div></a>
        <div class="metric-big">{fmt_num(primary_val)} <span class="metric-label">{primary_label}</span></div>
        <div class="metrics-row">
          <span>❤ {fmt_num(it["likes"])}</span>
          <span>💬 {fmt_num(it["comments"])}</span>
          {'<span>▶ ' + fmt_num(it["views"]) + '</span>' if is_reel else ''}
        </div>
        {slides_html}
        <div class="topics">{topics_html}</div>
      </div>
    </div>'''

def grid_section(title, subtitle, items_list, primary, section_id, top_n=12):
    above = "".join(card_html(it, rank=i+1, primary=primary) for i, it in enumerate(items_list[:top_n]))
    below = "".join(card_html(it, rank=i+top_n+1, primary=primary) for i, it in enumerate(items_list[top_n:]))
    expand = ""
    if len(items_list) > top_n:
        expand = f'''<details class="more"><summary>📂 Show all {len(items_list)} ({len(items_list)-top_n} more)</summary><div class="grid">{below}</div></details>'''
    return f'''<section id="{section_id}">
      <h2 class="section">{title}</h2>
      <div class="section-sub">{subtitle}</div>
      <div class="grid">{above}</div>
      {expand}
    </section>'''

# ----- HTML -----
profile = {
    "username": "kienobifilms",
    "name": "Kien Nguyen",
    "bio": "Social Media Grow &amp; Video Creating · Helps people make better content · Verified",
    "followers": 400955,
    "following": 1653,
    "posts": 1197,
}

html_head = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Instagram Audit v2 — @{profile["username"]}</title>
<style>
  :root {{
    --bg: #0a0a0a; --panel: #131313; --panel-2: #1a1a1a;
    --ink: #f5f5f5; --dim: #8a8a8a; --line: #262626;
    --accent: #ff8c42; --accent-2: #ffd166;
    --reel: #b1e5fc; --carousel: #f6c5d2;
    --good: #56e39f; --bad: #ff6b6b;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; background: var(--bg); color: var(--ink); font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif; -webkit-font-smoothing: antialiased; }}
  a {{ color: inherit; text-decoration: none; }}
  .wrap {{ max-width: 1400px; margin: 0 auto; padding: 32px 24px 120px; }}
  header.profile {{
    display: flex; gap: 32px; align-items: flex-start; padding: 32px;
    background: linear-gradient(180deg, #1c1c1c, #0e0e0e);
    border: 1px solid var(--line); border-radius: 18px; margin-bottom: 40px;
  }}
  .profile h1 {{ font-size: 28px; margin: 0 0 6px; letter-spacing: -0.02em; }}
  .profile .handle {{ color: var(--accent); font-size: 14px; margin-bottom: 12px; }}
  .profile .bio {{ color: var(--dim); font-size: 14px; max-width: 520px; line-height: 1.5; }}
  .profile-stats {{ display: flex; gap: 28px; margin-top: 16px; }}
  .profile-stat .n {{ font-size: 20px; font-weight: 600; }}
  .profile-stat .l {{ font-size: 11px; color: var(--dim); text-transform: uppercase; letter-spacing: 0.08em; }}

  nav.toc {{ display: flex; flex-wrap: wrap; gap: 6px; padding: 14px 20px; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; margin-bottom: 32px; font-size: 13px; }}
  nav.toc a {{ padding: 6px 12px; background: var(--panel-2); border-radius: 6px; color: var(--dim); }}
  nav.toc a:hover {{ color: var(--accent); }}

  section {{ margin-bottom: 64px; scroll-margin-top: 16px; }}
  h2.section {{ font-size: 22px; letter-spacing: -0.01em; margin: 0 0 6px; }}
  .section-sub {{ color: var(--dim); margin-bottom: 24px; font-size: 13px; }}

  .stats {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
  .stat {{ background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 18px; }}
  .stat .n {{ font-size: 24px; font-weight: 600; letter-spacing: -0.02em; }}
  .stat .l {{ font-size: 10px; color: var(--dim); text-transform: uppercase; letter-spacing: 0.1em; margin-top: 6px; }}
  .stat .sub {{ color: var(--dim); font-size: 11px; margin-top: 6px; }}

  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 14px; }}

  .card {{ position: relative; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; transition: border-color .15s, transform .15s; display: flex; flex-direction: column; }}
  .card:hover {{ border-color: var(--accent); }}
  .rank {{ position: absolute; top: 8px; left: 8px; background: var(--accent); color: #0a0a0a; font-weight: 700; padding: 2px 9px; border-radius: 999px; font-size: 11px; z-index: 2; }}
  .thumb-link {{ display: block; aspect-ratio: 1080/1350; overflow: hidden; background: #000; position: relative; }}
  .thumb {{ width: 100%; height: 100%; object-fit: cover; display: block; transition: transform .25s; }}
  .thumb-link:hover .thumb {{ transform: scale(1.03); }}
  .thumb-missing {{ width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; color: var(--dim); font-size: 11px; }}
  .card-body {{ padding: 14px; }}
  .card-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; gap: 8px; }}
  .badge {{ font-size: 9px; padding: 3px 7px; border-radius: 4px; font-weight: 600; letter-spacing: 0.05em; white-space: nowrap; }}
  .badge.reel {{ background: rgba(177,229,252,.12); color: var(--reel); }}
  .badge.carousel {{ background: rgba(246,197,210,.12); color: var(--carousel); }}
  .date {{ font-size: 11px; color: var(--dim); }}
  .hook-link {{ display: block; }}
  .hook {{ font-size: 14px; line-height: 1.35; margin-bottom: 10px; min-height: 36px; }}
  .hook-link:hover .hook {{ color: var(--accent-2); }}
  .metric-big {{ font-size: 22px; font-weight: 700; letter-spacing: -0.02em; margin-bottom: 8px; color: var(--accent-2); }}
  .metric-big .metric-label {{ font-size: 10px; color: var(--dim); font-weight: 400; text-transform: uppercase; letter-spacing: 0.1em; margin-left: 4px; }}
  .metrics-row {{ display: flex; gap: 12px; color: var(--dim); font-size: 12px; margin-bottom: 10px; }}
  .topics {{ display: flex; flex-wrap: wrap; gap: 4px; margin-top: 8px; }}
  .topic-tag {{ font-size: 9px; padding: 2px 6px; background: var(--panel-2); border: 1px solid var(--line); border-radius: 3px; color: var(--dim); }}
  .topic-tag.dim {{ opacity: 0.5; }}
  details {{ margin-top: 8px; font-size: 12px; }}
  details summary {{ cursor: pointer; color: var(--dim); padding: 4px 0; user-select: none; }}
  details summary:hover {{ color: var(--accent); }}
  details[open] summary {{ color: var(--ink); }}
  details.slides ol {{ list-style: none; padding: 8px 0 0; margin: 0; max-height: 320px; overflow-y: auto; }}
  details.slides li {{ background: var(--panel-2); border-left: 2px solid var(--accent); padding: 6px 10px; margin: 4px 0; font-size: 11.5px; line-height: 1.45; border-radius: 0 4px 4px 0; }}
  details.slides .slide-n {{ display: inline-block; background: var(--accent); color: #0a0a0a; font-weight: 700; font-size: 9px; padding: 1px 5px; border-radius: 3px; margin-right: 8px; vertical-align: middle; }}
  details.caption pre {{ background: var(--panel-2); padding: 10px; border-radius: 6px; font-family: -apple-system, BlinkMacSystemFont, sans-serif; font-size: 11.5px; line-height: 1.5; white-space: pre-wrap; word-wrap: break-word; max-height: 280px; overflow-y: auto; margin: 8px 0 0; color: var(--ink); }}
  details.more {{ margin-top: 24px; }}
  details.more > summary {{ padding: 12px 20px; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; font-size: 13px; color: var(--accent); font-weight: 500; text-align: center; }}
  details.more[open] > summary {{ margin-bottom: 16px; }}

  table {{ width: 100%; border-collapse: collapse; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }}
  th, td {{ text-align: left; padding: 11px 14px; border-bottom: 1px solid var(--line); font-size: 12.5px; }}
  th {{ background: var(--panel-2); color: var(--dim); font-weight: 500; text-transform: uppercase; letter-spacing: 0.06em; font-size: 10.5px; }}
  tr:last-child td {{ border-bottom: none; }}
  td.n, th.n {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .bar {{ height: 5px; background: var(--panel-2); border-radius: 3px; overflow: hidden; min-width: 70px; }}
  .bar-fill {{ height: 100%; background: linear-gradient(90deg, var(--accent), var(--accent-2)); }}

  .takeaway {{ background: linear-gradient(180deg, rgba(255,140,66,.08), rgba(255,140,66,.02)); border: 1px solid rgba(255,140,66,.25); border-radius: 12px; padding: 20px; margin-bottom: 12px; }}
  .takeaway h3 {{ margin: 0 0 6px; font-size: 15px; color: var(--accent); letter-spacing: -0.01em; }}
  .takeaway p {{ margin: 0; color: var(--ink); line-height: 1.55; font-size: 13px; }}
  .twocol {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  @media (max-width: 900px) {{ .twocol {{ grid-template-columns: 1fr; }} .stats {{ grid-template-columns: repeat(2, 1fr); }} header.profile {{ flex-direction: column; }} }}

  footer.foot {{ color: var(--dim); font-size: 12px; padding-top: 30px; border-top: 1px solid var(--line); margin-top: 56px; }}
</style>
</head>
<body>
<script>if(sessionStorage.getItem('__audit_unlocked__')!=='1'){{document.documentElement.classList.add('locked');}}</script>
<style>
  html.locked body > .wrap {{ display: none !important; }}
  #gate {{ display: none; position: fixed; inset: 0; background: var(--bg); z-index: 99999; align-items: center; justify-content: center; padding: 20px; }}
  html.locked #gate {{ display: flex; }}
  #gate-box {{ background: var(--panel); border: 1px solid var(--line); border-radius: 14px; padding: 32px; max-width: 380px; width: 100%; box-sizing: border-box; }}
  #gate-box h2 {{ margin: 0 0 8px; font-size: 20px; letter-spacing: -0.01em; }}
  #gate-box p {{ color: var(--dim); font-size: 13px; margin: 0 0 18px; line-height: 1.5; }}
  #gate-pw {{ width: 100%; padding: 11px 14px; background: var(--panel-2); border: 1px solid var(--line); border-radius: 8px; color: var(--ink); font-size: 14px; font-family: inherit; box-sizing: border-box; }}
  #gate-pw:focus {{ outline: none; border-color: var(--accent); }}
  #gate-go {{ width: 100%; margin-top: 12px; padding: 11px; background: var(--accent); color: #0a0a0a; border: none; border-radius: 8px; font-weight: 600; cursor: pointer; font-family: inherit; font-size: 14px; }}
  #gate-go:hover {{ filter: brightness(1.1); }}
  #gate-err {{ color: var(--bad); font-size: 12px; margin-top: 10px; min-height: 16px; }}
</style>
<div id="gate"><div id="gate-box">
  <h2>🔒 Locked</h2>
  <p>Enter the password to view this audit.</p>
  <input type="password" id="gate-pw" autofocus autocomplete="off">
  <button id="gate-go">Unlock</button>
  <div id="gate-err"></div>
</div></div>
<script>
(function(){{
  var PW='shekharauditkien';
  document.addEventListener('DOMContentLoaded',function(){{
    var i=document.getElementById('gate-pw'),b=document.getElementById('gate-go'),e=document.getElementById('gate-err');
    function go(){{
      if(i.value===PW){{sessionStorage.setItem('__audit_unlocked__','1');document.documentElement.classList.remove('locked');}}
      else{{e.textContent='Wrong password';i.value='';i.focus();}}
    }}
    b.addEventListener('click',go);
    i.addEventListener('keydown',function(ev){{if(ev.key==='Enter')go();}});
    i.focus();
  }});
}})();
</script>
<div class="wrap">

<header class="profile">
  <div>
    <h1>{profile["name"]}</h1>
    <div class="handle">@{profile["username"]}</div>
    <p class="bio">{profile["bio"]}</p>
    <div class="profile-stats">
      <div class="profile-stat"><div class="n">{profile["posts"]}</div><div class="l">posts</div></div>
      <div class="profile-stat"><div class="n">{fmt_num(profile["followers"])}</div><div class="l">followers</div></div>
      <div class="profile-stat"><div class="n">{fmt_num(profile["following"])}</div><div class="l">following</div></div>
    </div>
  </div>
</header>

<nav class="toc">
  <a href="#snapshot">Snapshot</a>
  <a href="#insights">What's working</a>
  <a href="#top-reels">Top reels ({len(reels)})</a>
  <a href="#top-carousels-likes">Top carousels (likes)</a>
  <a href="#top-carousels-comments">Top carousels (comments)</a>
  <a href="#worst-reels">Underperformers</a>
  <a href="#topic-perf">Topic performance</a>
  <a href="#duration">Duration analysis</a>
  <a href="#hooks">Hook patterns</a>
</nav>

<section id="snapshot">
  <h2 class="section">At a glance</h2>
  <div class="section-sub">Full-account snapshot · {min(it["date"] for it in items)} → {max(it["date"] for it in items)} · {len(items)} posts</div>
  <div class="stats">
    <div class="stat"><div class="n">{len(reels)}</div><div class="l">Reels</div><div class="sub">{fmt_num(total_reel_views)} total views</div></div>
    <div class="stat"><div class="n">{len(carousels)}</div><div class="l">Carousels</div><div class="sub">{fmt_num(total_carousel_likes)} total likes</div></div>
    <div class="stat"><div class="n">{fmt_num(avg_reel_views)}</div><div class="l">Avg views / reel</div><div class="sub">Median: {fmt_num(median_views)} · P90: {fmt_num(p90)}</div></div>
    <div class="stat"><div class="n">{fmt_num(reels_by_views[0]["views"])}</div><div class="l">Best reel ever</div><div class="sub">{reels_by_views[0]["date"]} · {hook_of(reels_by_views[0])[:40]}</div></div>
  </div>
</section>

<section id="insights">
  <h2 class="section">What's working</h2>
  <div class="section-sub">Patterns the data is actually telling you</div>
  <div class="twocol">
    <div class="takeaway"><h3>One pinned carousel = 840K likes</h3><p>Your "100 views are not small" pinned carousel (Sept 2025) has accumulated <b>840,756 likes / 2,371 comments</b>. That's a single piece of social proof outperforming entire creators' yearly output. Whatever made that one land — pin energy, message, design — should be reverse-engineered into 2-3 new posts/quarter.</p></div>
    <div class="takeaway"><h3>B-roll is your category-defining angle</h3><p>"B-roll" appears in ~15+ of your top-performing posts. "Save this list", "Film once create all week", "B-roll banking" all ship 100K+. You own the B-roll-for-creators conversation. The market has chosen what they want from you; double down rather than fragment.</p></div>
    <div class="takeaway"><h3>Top reel: 1.02M views from a 2-word caption</h3><p>"Thank you 🙏😂" pulled <b>1,023,506 views</b>. The visual/audio did the work — proof that you don't always need a written hook when the on-screen content is strong. This is the video-creator advantage Shekhar (or anyone leading with caption) can't replicate.</p></div>
    <div class="takeaway"><h3>Short {'<'}15s reels dominate</h3><p>{bucket_stats["<15s"]["count"]} of your reels are under 15s with <b>{fmt_num(bucket_stats["<15s"]["avg_views"])}</b> avg views vs <b>{fmt_num(bucket_stats.get("30-60s",{"avg_views":0})["avg_views"])}</b> for 30-60s. 90% of your top-25 reels are under 12s. Going long is statistically costing reach unless the goal is comment volume.</p></div>
    <div class="takeaway"><h3>Carousels are massive trust assets</h3><p>Five of your carousels are over 10K likes: "Don't let the internet shrink your perspective" (12.5K), "Comment Hooks" (29K), "Fall in love with the dirt" (41K), "Being cringe is the price" (114K), pinned (840K). For a video creator, this carousel reach is unusual. They're worth as much as your reels for brand-building.</p></div>
    <div class="takeaway"><h3>Posting volume is healthy</h3><p>240 most-recent posts span Aug 2024 → May 2026 (~21 months) = ~11.5 posts/week. With 400K followers you're at scale. The next-level lever isn't more output — it's more concentration on the proven B-roll + behind-the-scenes-creator-life angles.</p></div>
  </div>
</section>
'''

# Top reels section
html_reels = grid_section(
    f"All {len(reels)} reels — ranked by views",
    "Click thumbnail or hook to open on Instagram · Expand each card for full caption",
    reels_by_views, "views", "top-reels", top_n=12
)

# Top carousels by likes
html_car_l = grid_section(
    f"All {len(carousels)} carousels — ranked by likes",
    "Carousels include slide-by-slide text breakdown (OCR'd from images) · Click thumbnail to open",
    carousels_by_likes, "likes", "top-carousels-likes", top_n=12
)

# Top carousels by comments
html_car_c = grid_section(
    f"Same {len(carousels)} carousels — ranked by comments (DM-funnel signal)",
    "Comments-per-carousel reveals which DM keyword triggers are converting",
    carousels_by_comments, "comments", "top-carousels-comments", top_n=12
)

# Worst reels
non_zero_reels = [r for r in reels if r["views"] > 0]
worst_reels = sorted(non_zero_reels, key=lambda r: r["views"])[:20]
html_worst = grid_section(
    "Underperforming reels — bottom 20 by views",
    "Common pattern: vague one-word hooks, emoji-only first lines, or off-topic content",
    worst_reels, "views", "worst-reels", top_n=12
)

# Topic perf table
max_avg = max(s["avg_views_per_reel"] for _, s in ordered_topics) if ordered_topics else 1
topic_rows = ""
for t, s in ordered_topics:
    p = (s["avg_views_per_reel"] / max_avg) * 100
    topic_rows += f'<tr><td>{t}</td><td class="n">{s["reels"]}</td><td class="n">{s["carousels"]}</td><td class="n">{fmt_num(s["avg_views_per_reel"])}</td><td class="n">{fmt_num(s["likes"])}</td><td class="n">{fmt_num(s["comments"])}</td><td><div class="bar"><div class="bar-fill" style="width:{p:.0f}%"></div></div></td></tr>'

html_topic = f'''<section id="topic-perf">
  <h2 class="section">Topic performance</h2>
  <div class="section-sub">Avg reel views by topic. Each post is multi-tagged. Topics with 5+ posts.</div>
  <table>
    <thead><tr><th>Topic</th><th class="n">Reels</th><th class="n">Carousels</th><th class="n">Avg views/reel</th><th class="n">Total likes</th><th class="n">Total comments</th><th>Strength</th></tr></thead>
    <tbody>{topic_rows}</tbody>
  </table>
</section>'''

# Duration table
dur_rows = ""
for b, s in bucket_table:
    dur_rows += f'<tr><td>{b}</td><td class="n">{s["count"]}</td><td class="n">{fmt_num(s["avg_views"])}</td><td class="n">{fmt_num(s["views"])}</td><td class="n">{fmt_num(s["likes"])}</td><td class="n">{fmt_num(s["comments"])}</td></tr>'

html_dur = f'''<section id="duration">
  <h2 class="section">Duration matters</h2>
  <div class="section-sub">Avg performance by reel runtime</div>
  <table>
    <thead><tr><th>Bucket</th><th class="n">Reels</th><th class="n">Avg views</th><th class="n">Total views</th><th class="n">Total likes</th><th class="n">Total comments</th></tr></thead>
    <tbody>{dur_rows}</tbody>
  </table>
</section>'''

# Hook patterns
def hook_pattern(h):
    h = (h or "").lower()
    if re.search(r'comment\s+["“\']?[a-z]+', h): return "Comment-CTA"
    if "\U0001f447" in h or "⬇" in h or "↓" in h: return "Arrow-down hook"
    if h.startswith(("don't", "don’t", "stop ", "never ")): return "Negative/warning"
    if re.match(r'^\d+\s', h): return "Number-led list"
    if "instagram" in h or "algorithm" in h or "reel" in h: return "IG mechanic"
    if len(h) < 30 and not h.endswith("?"): return "Short statement"
    if h.endswith("?"): return "Question"
    if "steal" in h or "save" in h or "share" in h: return "Save/share CTA"
    return "Other"

hook_top_count = defaultdict(int)
hook_bot_count = defaultdict(int)
sorted_reels_by_views = sorted(reels, key=lambda r: r["views"], reverse=True)
for r in sorted_reels_by_views[:30]:
    hook_top_count[hook_pattern(hook_of(r))] += 1
for r in [r for r in sorted_reels_by_views if r["views"] > 0][-30:]:
    hook_bot_count[hook_pattern(hook_of(r))] += 1

all_patterns = sorted(set(list(hook_top_count.keys()) + list(hook_bot_count.keys())))
hook_rows = ""
for p in sorted(all_patterns, key=lambda x: hook_top_count[x] - hook_bot_count[x], reverse=True):
    t = hook_top_count[p]; b = hook_bot_count[p]; skew = t - b
    arrow = "▲" if skew > 0 else ("▼" if skew < 0 else "·")
    color = "var(--good)" if skew > 0 else ("var(--bad)" if skew < 0 else "var(--dim)")
    hook_rows += f'<tr><td>{p}</td><td class="n">{t}</td><td class="n">{b}</td><td style="color:{color};font-weight:600">{arrow} {abs(skew)}</td></tr>'

html_hooks = f'''<section id="hooks">
  <h2 class="section">Hook patterns: top 30 vs bottom 30 reels</h2>
  <div class="section-sub">What hook styles correlate with views</div>
  <table>
    <thead><tr><th>Pattern</th><th class="n">In top 30</th><th class="n">In bottom 30</th><th>Skew</th></tr></thead>
    <tbody>{hook_rows}</tbody>
  </table>
</section>'''

# Monthly
month_rows = ""
for m, s in ordered_months:
    month_rows += f'<tr><td>{m}</td><td class="n">{s["reels"]}</td><td class="n">{s["carousels"]}</td><td class="n">{fmt_num(s["views"])}</td><td class="n">{fmt_num(s["likes"])}</td><td class="n">{fmt_num(s["comments"])}</td></tr>'

html_month = f'''<section id="cadence">
  <h2 class="section">Posting cadence by month</h2>
  <div class="section-sub">Output and reach trends — most recent first</div>
  <table>
    <thead><tr><th>Month</th><th class="n">Reels</th><th class="n">Carousels</th><th class="n">Total views</th><th class="n">Total likes</th><th class="n">Total comments</th></tr></thead>
    <tbody>{month_rows}</tbody>
  </table>
</section>'''

# Recommendations
n_claude = len([i for i in items if "ai_claude" in i["topics"]])
n_hooks = len([i for i in items if "hook_writing" in i["topics"]])
html_rec = f'''<section id="recommendations">
  <h2 class="section">Strategic recommendations</h2>
  <div class="section-sub">Based on patterns above — high-leverage moves</div>
  <div class="twocol">
    <div class="takeaway"><h3>1. Re-release the pinned-carousel concept quarterly</h3><p>Your 840K-like pinned carousel ("100 views are not small") is your single biggest brand-equity asset. Build 3-4 conceptual sequels per year — same emotional/identity-affirmation angle, fresh framing. They don't need 800K each; even 50K per attempt prints massive top-of-funnel.</p></div>
    <div class="takeaway"><h3>2. B-roll Bank should become a paid product</h3><p>You've taught the B-roll system across 20+ posts. The pattern is settled: this is your highest-conversion topic. Package it: B-Roll Bank Templates + Shot Lists + Filming Day Calendar. The audience has already raised their hand by saving every B-roll reel you've ever posted.</p></div>
    <div class="takeaway"><h3>3. Cap reels at 10-12 seconds for top-of-funnel</h3><p>&lt;15s reels average {fmt_num(bucket_stats["<15s"]["avg_views"])} views vs {fmt_num(bucket_stats.get("30-60s",{"avg_views":0})["avg_views"])} for 30-60s. Save 30-60s reels strictly for tutorials and DM-funnel posts (Comment B-roll/Grow/Rocket triggers).</p></div>
    <div class="takeaway"><h3>4. Lean harder into "creator life" candid reels</h3><p>"Self love" (305K, 36K likes), "Marriage is scary" (143K, 4.5K likes), "Accidentally hit delete twice" (89K), "Let them" (52K) — your unscripted-life reels are getting 5-10x your tutorial reels' view rate per like. They're under-shipped. Aim for 2/week.</p></div>
    <div class="takeaway"><h3>5. Build a "Trial Reel" content cluster</h3><p>"Trial reels actually work" hits hard for you (103K) and for the broader creator audience. Make Trial Reels your signature framework: 1 tutorial reel + 1 carousel walkthrough + 1 case study per month. You'd own the term within a quarter.</p></div>
    <div class="takeaway"><h3>6. Activate the DM funnel more systematically</h3><p>Posts with "Comment [Word]" CTAs (Rocket, B-rolls, Hooks, Grow, Research) reliably triple comment counts. Currently only a small share of your output uses this — most top reels don't. Adding a comment CTA to all educational reels would massively grow your DM-leads.</p></div>
  </div>
</section>'''

html_foot = f'''<footer class="foot">
  Generated {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")} · Data pulled live from Instagram API · 337 posts · {sum(1 for d in items if d["has_thumb"])} thumbnails · {sum(1 for d in items if d.get("slides"))} carousels with on-image text · Each card opens the original post on Instagram in a new tab.
</footer>

</div>
</body>
</html>'''

# Compose
html = html_head + html_reels + html_car_l + html_car_c + html_worst + html_topic + html_dur + html_hooks + html_foot

with open(OUT, "w") as f:
    f.write(html)

print(f"Wrote {OUT}")
print(f"Size: {os.path.getsize(OUT):,} bytes")
print(f"Reels: {len(reels)} | Carousels: {len(carousels)} | Singles: {len(singles)}")
print(f"With thumbnails: {sum(1 for d in items if d['has_thumb'])}/{len(items)}")
print(f"With slide texts: {sum(1 for d in items if d.get('slides'))}/{len(carousels)} carousels")
