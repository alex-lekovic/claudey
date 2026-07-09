#!/usr/bin/env python3
"""Build the contact sheet (HTML) + ranked shortlist (Markdown) from candidates.json.

Network egress is blocked in this environment, so instead of local Playwright
screenshots the contact sheet uses client-side screenshot services rendered by
the *viewer's* browser when they open the file:
  - current site:  WordPress mShots  https://s0.wp.com/mshots/v1/<url>?w=1024
  - archived site: mShots of the Wayback Machine URL for the requested window
Each tile also links to the live site and the Wayback calendar for 2023-2024.
"""
import json, html, urllib.parse, pathlib, sys

HERE = pathlib.Path(__file__).parent
cands = json.loads((HERE / "candidates.json").read_text())

def mshot(url, w=1024):
    return f"https://s0.wp.com/mshots/v1/{urllib.parse.quote(url, safe='')}?w={w}"

def thum(url, w=1024):
    # thum.io wants the raw URL appended un-encoded
    return f"https://image.thum.io/get/width/{w}/noanimate/{url}"

def wayback(url, ts="20240101000000"):
    return f"https://web.archive.org/web/{ts}/{url}"

def score_total(c):
    s = c["scores"]
    return s["coast"] + s["hero"] + s["awards"]

cands.sort(key=lambda c: (-c["scores"]["hero"], -score_total(c)))

# ---------------- HTML contact sheet ----------------
tiles = []
for c in cands:
    name = html.escape(c["name"])
    loc = html.escape(f'{c["town"]}, {c["state"]}')
    awards = html.escape(c.get("awards") or "no 2023/24 award evidence found")
    site = c.get("website")
    coast = html.escape(c.get("coastal_note", ""))
    heron = html.escape(c.get("hero_note", ""))
    total = score_total(c)
    if site:
        cur = (f'<a href="{html.escape(site)}" target="_blank">'
               f'<img loading="lazy" src="{mshot(site)}" data-primary="{mshot(site)}" '
               f'data-fallback="{html.escape(thum(site))}" alt="current homepage of {name}"></a>')
        wb_url = wayback(site)
        arc = (f'<a href="{html.escape(wb_url)}" target="_blank">'
               f'<img loading="lazy" src="{mshot(wb_url)}" data-primary="{mshot(wb_url)}" '
               f'data-fallback="{html.escape(thum(wb_url))}" alt="2023-24 archived homepage of {name}"></a>')
        links = (f'<a href="{html.escape(site)}" target="_blank">site</a> · '
                 f'<a href="https://web.archive.org/web/2024*/{html.escape(site)}" target="_blank">wayback 2024</a> · '
                 f'<a href="https://web.archive.org/web/2023*/{html.escape(site)}" target="_blank">2023</a>')
    else:
        cur = '<div class="noshot">no website found</div>'
        arc = '<div class="noshot">—</div>'
        links = html.escape(c.get("presence", "") or "no site")
    tiles.append(f"""
  <div class="tile{' top' if c['scores']['hero'] >= 7 else ''}">
    <h2>{name} <span class="score">{total}/30</span></h2>
    <p class="meta">{loc} — {coast}</p>
    <div class="shots">
      <figure><figcaption>current</figcaption>{cur}</figure>
      <figure><figcaption>wayback ~2023/24</figcaption>{arc}</figure>
    </div>
    <p class="hero">{heron}</p>
    <p class="awards">🏅 {awards}</p>
    <p class="links">{links}</p>
  </div>""")

page = f"""<!doctype html>
<html><head><meta charset="utf-8">
<title>AU coastal olive grove hunt — contact sheet</title>
<style>
 body {{ font: 14px/1.45 system-ui, sans-serif; margin: 20px; background:#101418; color:#e8e6e3; }}
 h1 {{ font-size: 20px; }}
 .note {{ background:#1d2733; border:1px solid #33465c; padding:10px 14px; border-radius:8px; max-width:1100px; }}
 .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(480px,1fr)); gap:18px; margin-top:18px; }}
 .tile {{ background:#181f27; border:1px solid #2a3644; border-radius:10px; padding:14px; }}
 .tile.top {{ border-color:#c9a227; box-shadow:0 0 0 1px #c9a227; }}
 .tile h2 {{ font-size:16px; margin:0 0 4px; }}
 .score {{ float:right; color:#c9a227; font-weight:600; }}
 .meta {{ color:#9fb2c5; margin:2px 0 8px; }}
 .shots {{ display:flex; gap:10px; }}
 figure {{ margin:0; flex:1; min-width:0; }}
 figcaption {{ font-size:11px; color:#7d8fa3; margin-bottom:3px; text-transform:uppercase; letter-spacing:.06em; }}
 img {{ width:100%; aspect-ratio:4/3; object-fit:cover; object-position:top; border-radius:6px; background:#0b0e12; }}
 .noshot {{ width:100%; aspect-ratio:4/3; display:flex; align-items:center; justify-content:center; color:#66788c; border:1px dashed #33465c; border-radius:6px; }}
 .hero {{ color:#d7e3ef; }}
 .awards {{ color:#cbb97a; }}
 .links a {{ color:#6fb3ff; }}
 a {{ color:#6fb3ff; }}
</style></head><body>
<h1>Australian coastal olive grove hunt — contact sheet ({len(cands)} candidates)</h1>
<div class="note"><b>How to read this:</b> screenshots are NOT embedded — they render <i>live in your
browser</i> via public screenshot services (this build environment had no internet egress, so nothing
could be downloaded at build time). <b>This page must be opened in a normal browser tab</b> — inside the
claude.ai file preview all external images are blocked and every tile will be blank.
On first load the mShots service returns grey "queued" placeholders while it renders each site —
wait ~60s, then hit <button onclick="reloadTiles()">↻ reload tiles</button>. Images that fail entirely
fall back to a second service (thum.io) automatically. Gold-bordered tiles are the strongest
"big scenic ocean hero" candidates. Each tile links to the live site and its Wayback Machine
2023/2024 calendars for redesign checks.</div>
<script>
function reloadTiles() {{
  document.querySelectorAll('img[data-primary]').forEach(img => {{
    img.dataset.tried = '';
    img.src = img.dataset.primary + '&r=' + Date.now();
  }});
}}
document.addEventListener('error', e => {{
  const img = e.target;
  if (img.tagName !== 'IMG' || !img.dataset.fallback) return;
  if (!img.dataset.tried) {{ img.dataset.tried = '1'; img.src = img.dataset.fallback; }}
  else {{ img.style.opacity = .25; img.title = 'both screenshot services failed for this URL'; }}
}}, true);
</script>
<div class="grid">{''.join(tiles)}
</div></body></html>"""

(HERE / "contact_sheet.html").write_text(page)

# ---------------- Markdown shortlist ----------------
lines = ["# Ranked shortlist — AU coastal olive grove hunt",
         "",
         "Scores: (a) coastal/cliff proximity /10 · (b) landing page = big scenic estate+ocean hero /10 · (c) presence in 2023/24 award lists /10.",
         ""]
for i, c in enumerate(sorted(cands, key=lambda c: -score_total(c)), 1):
    s = c["scores"]
    lines.append(f"## {i}. {c['name']} — {c['town']}, {c['state']}  ·  **{score_total(c)}/30**")
    if c.get("website"):
        lines.append(f"- **Site:** {c['website']}  ·  [Wayback 2023](https://web.archive.org/web/2023*/{c['website']}) / [2024](https://web.archive.org/web/2024*/{c['website']})")
    lines.append(f"- **Coast {s['coast']}/10** — {c.get('coastal_note','')}")
    lines.append(f"- **Hero {s['hero']}/10** — {c.get('hero_note','')}")
    lines.append(f"- **Awards {s['awards']}/10** — {c.get('awards') or 'no 2023/24 evidence found'}")
    if c.get("verdict"):
        lines.append(f"- **Verdict:** {c['verdict']}")
    lines.append("")
(HERE / "shortlist.md").write_text("\n".join(lines))
print(f"built contact_sheet.html ({len(cands)} tiles) and shortlist.md")
