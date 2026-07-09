#!/usr/bin/env python3
"""Build a fully self-contained contact sheet: real screenshots (current + Wayback
2023/24) embedded as base64 data URIs. No external image requests at view time.
Also refresh the markdown shortlist."""
import json, base64, html, pathlib, io
from PIL import Image

HERE = pathlib.Path(__file__).parent
SHOTS = HERE / "shots"
cands = json.loads((HERE / "candidates.json").read_text())
manifest = json.loads((HERE / "shots_manifest.json").read_text())

def slug(name):
    import re
    return re.sub(r'^-|-$', '', re.sub(r'[^a-z0-9]+', '-', name.lower()))

def datauri(fname, W=900, crop_hero=True):
    """Load a screenshot, crop to the top hero band, downscale, encode as JPEG data URI."""
    if not fname: return None
    p = SHOTS / fname
    if not p.exists() or p.stat().st_size < 1000: return None
    try:
        im = Image.open(p).convert("RGB")
    except Exception:
        return None
    w, h = im.size
    if crop_hero and not fname.endswith("__og.img"):
        # keep the top hero band at ~16:10; screenshots are tall full pages
        band = int(w * 10 / 16)
        im = im.crop((0, 0, w, min(h, band)))
    # downscale to width W
    if im.width > W:
        im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=80, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

def total(c):
    s = c["scores"]; return s["coast"] + s["hero"] + s["awards"]

# hero-first, then total
cands.sort(key=lambda c: (-c["scores"]["hero"], -total(c)))

tiles = []
for c in cands:
    id_ = slug(c["name"]); m = manifest.get(id_, {})
    name = html.escape(c["name"]); loc = html.escape(f'{c["town"]}, {c["state"]}')
    awards = html.escape(c.get("awards") or "no 2023/24 award evidence found")
    coast = html.escape(c.get("coastal_note", "")); heron = html.escape(c.get("hero_note", ""))
    verdict = html.escape(c.get("verdict","")); site = c.get("website")
    cur = datauri(m.get("current")); wb = datauri(m.get("wayback")); og = datauri(m.get("ogFile"))
    t = total(c)

    def imgblock(uri, cap, link):
        if uri:
            inner = f'<img loading="lazy" src="{uri}" alt="{cap} {name}">'
        else:
            inner = f'<div class="noshot">{cap}<br>not captured</div>'
        if link:
            inner = f'<a href="{html.escape(link)}" target="_blank" rel="noopener">{inner}</a>'
        return f'<figure><figcaption>{cap}</figcaption>{inner}</figure>'

    shots = imgblock(cur, "current", site) + imgblock(wb, "wayback ~2023/24", m.get("waybackUrl"))
    if og and not cur:
        shots += imgblock(og, "og:image", site)

    linkrow = []
    if site: linkrow.append(f'<a href="{html.escape(site)}" target="_blank" rel="noopener">live site</a>')
    if site: linkrow.append(f'<a href="https://web.archive.org/web/2024*/{html.escape(site)}" target="_blank" rel="noopener">wayback 2024</a>')
    if m.get("waybackUrl"): linkrow.append(f'<a href="{html.escape(m["waybackUrl"])}" target="_blank" rel="noopener">archived snap</a>')
    if not site: linkrow.append(html.escape(c.get("presence","no website")))

    tiles.append(f"""
  <div class="tile{' top' if c['scores']['hero'] >= 7 else ''}">
    <h2>{name} <span class="score">{t}/30</span></h2>
    <p class="meta">{loc}</p>
    <p class="sub">{coast}</p>
    <div class="shots">{shots}</div>
    <p class="hero"><b>Hero:</b> {heron}</p>
    <p class="awards">🏅 {awards}</p>
    <p class="verdict">{verdict}</p>
    <p class="links">{' · '.join(linkrow)}</p>
  </div>""")

n_cur = sum(1 for c in cands if datauri(manifest.get(slug(c["name"]),{}).get("current")))
n_wb  = sum(1 for c in cands if datauri(manifest.get(slug(c["name"]),{}).get("wayback")))

page = f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>AU coastal olive grove hunt — contact sheet</title>
<style>
 body {{ font: 14px/1.5 system-ui, -apple-system, sans-serif; margin: 0; background:#0e1216; color:#e8e6e3; }}
 header {{ padding: 20px 24px; border-bottom:1px solid #263241; position:sticky; top:0; background:#0e1216ee; backdrop-filter:blur(6px); z-index:5; }}
 h1 {{ font-size: 19px; margin:0 0 6px; }}
 .note {{ color:#9fb2c5; max-width:1000px; font-size:13px; }}
 .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(520px,1fr)); gap:18px; padding:20px 24px; }}
 .tile {{ background:#161d25; border:1px solid #26313d; border-radius:12px; padding:16px; }}
 .tile.top {{ border-color:#c9a227; box-shadow:0 0 0 1px #c9a227; }}
 .tile h2 {{ font-size:16px; margin:0 0 3px; }}
 .score {{ float:right; color:#c9a227; font-weight:600; }}
 .meta {{ color:#cfe0f0; margin:0 0 2px; font-weight:600; }}
 .sub {{ color:#8fa3b6; margin:0 0 10px; font-size:12.5px; }}
 .shots {{ display:flex; gap:10px; }}
 figure {{ margin:0; flex:1; min-width:0; }}
 figcaption {{ font-size:10.5px; color:#7d8fa3; margin-bottom:4px; text-transform:uppercase; letter-spacing:.07em; }}
 img {{ width:100%; aspect-ratio:16/10; object-fit:cover; object-position:top; border-radius:7px; background:#0b0e12; display:block; }}
 .noshot {{ width:100%; aspect-ratio:16/10; display:flex; flex-direction:column; align-items:center; justify-content:center; color:#66788c; border:1px dashed #33465c; border-radius:7px; font-size:12px; text-align:center; }}
 .hero {{ color:#d7e3ef; margin:10px 0 4px; }}
 .awards {{ color:#cbb97a; margin:4px 0; }}
 .verdict {{ color:#b8c6d4; font-style:italic; margin:6px 0; font-size:13px; }}
 .links {{ margin:8px 0 0; font-size:12.5px; }}
 a {{ color:#6fb3ff; text-decoration:none; }} a:hover {{ text-decoration:underline; }}
</style></head><body>
<header>
<h1>Australian coastal olive grove hunt — {len(cands)} candidates · {n_cur} live + {n_wb} archived screenshots embedded</h1>
<div class="note">Real rendered screenshots, embedded as base64 — this file is fully self-contained and needs no internet.
<b>Left = current homepage, right = closest Wayback Machine snapshot from 2023–2024</b> (the version you'd have seen then; sites get redesigned).
Gold-bordered tiles are the strongest "big full-bleed scenic estate + ocean hero" matches. Sorted ocean-hero first. Click any shot to open the source.</div>
</header>
<div class="grid">{''.join(tiles)}
</div></body></html>"""

(HERE / "contact_sheet.html").write_text(page)
print(f"built contact_sheet.html: {len(cands)} tiles, {n_cur} current + {n_wb} wayback screenshots embedded")

# ---- refresh shortlist top section (keep existing appended log) ----
lines = ["# Ranked shortlist — AU coastal olive grove hunt (v2, real screenshots)","",
 f"Now backed by the actual AIOA results-book PDFs (2023/24/25 producer indexes parsed) and **real rendered screenshots** — current homepage + closest 2023–24 Wayback snapshot — embedded in `contact_sheet.html`.",
 "",
 "Scores: (a) coastal/cliff proximity /10 · (b) landing page = big scenic estate+ocean hero /10 · (c) presence in 2023/24 award lists /10.",""]
for i, c in enumerate(sorted(cands, key=lambda c:-total(c)), 1):
    s = c["scores"]; id_ = slug(c["name"]); m = manifest.get(id_,{})
    shots_note = []
    if m.get("current"): shots_note.append("current ✓")
    if m.get("wayback"): shots_note.append("wayback ✓")
    sn = f"  _(screenshots: {', '.join(shots_note)})_" if shots_note else ""
    lines.append(f"## {i}. {c['name']} — {c['town']}, {c['state']}  ·  **{total(c)}/30**{sn}")
    if c.get("website"): lines.append(f"- **Site:** {c['website']}")
    lines.append(f"- **Coast {s['coast']}/10** — {c.get('coastal_note','')}")
    lines.append(f"- **Hero {s['hero']}/10** — {c.get('hero_note','')}")
    lines.append(f"- **Awards {s['awards']}/10** — {c.get('awards') or 'no 2023/24 evidence found'}")
    if c.get("verdict"): lines.append(f"- **Verdict:** {c['verdict']}")
    lines.append("")
(HERE / "shortlist.md").write_text("\n".join(lines))
print("refreshed shortlist.md")
