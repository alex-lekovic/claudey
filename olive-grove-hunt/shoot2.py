#!/usr/bin/env python3
"""Server-side screenshots via microlink (rendered remotely, downloaded through the
working curl->proxy path, since headless chromium can't reach the loopback proxy here).
Current homepage + closest 2023-24 Wayback snapshot for each candidate. Resilient:
per-site try/except, logs every failure, never aborts. Embeds nothing here — just
downloads PNGs + writes a manifest for the builder.
"""
import json, subprocess, pathlib, time, sys, urllib.parse, re

HERE = pathlib.Path(__file__).parent
SHOTS = HERE / "shots"; SHOTS.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
cands = json.loads((HERE / "candidates.json").read_text())

def curl(url, out=None, timeout=70):
    cmd = ["curl", "-sSL", "-A", UA, "-m", str(timeout)]
    if out: cmd += ["-o", str(out)]
    cmd.append(url)
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout+15)
        return r.stdout if not out else (r.returncode == 0)
    except subprocess.TimeoutExpired:
        return b"" if not out else False

def slug(name):
    return re.sub(r'^-|-$', '', re.sub(r'[^a-z0-9]+', '-', name.lower()))

def microlink_shot(target_url, out_png, tries=3):
    """Ask microlink to render target_url; download resulting PNG to out_png. Returns True/err."""
    api = ("https://api.microlink.io/?url=" + urllib.parse.quote(target_url, safe='') +
           "&screenshot=true&meta=false&force=false&waitUntil=networkidle2&type=png")
    for attempt in range(tries):
        raw = curl(api)
        try:
            j = json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            time.sleep(6); continue
        if j.get("status") == "success" and j.get("data", {}).get("screenshot", {}).get("url"):
            purl = j["data"]["screenshot"]["url"]
            if microlink_download(purl, out_png):
                return True
        else:
            # rate limited or fail
            code = j.get("statusCode") or (j.get("data") or {}).get("statusCode")
            if j.get("status") == "fail" and "rate" in json.dumps(j).lower():
                return f"rate-limited"
            time.sleep(6)
    return "no-screenshot"

def microlink_download(purl, out_png):
    ok = curl(purl, out=out_png)
    if ok and out_png.exists() and out_png.stat().st_size > 20000:
        # sanity: PNG magic
        with open(out_png, "rb") as f:
            if f.read(4) == b"\x89PNG":
                return True
    return False

def og_image(site):
    html = curl(site).decode("utf-8", "replace")
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
    if not m:
        m = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', html, re.I)
    if not m:
        m = re.search(r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
    return m.group(1) if m else None

def wayback_ts(site):
    clean = re.sub(r'^https?://', '', site).rstrip('/')
    cdx = ("https://web.archive.org/cdx/search/cdx?url=" + urllib.parse.quote(clean) +
           "&from=20230101&to=20241231&output=json&filter=statuscode:200&filter=mimetype:text/html"
           "&collapse=timestamp:8&limit=60")
    raw = curl(cdx)
    try:
        rows = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return None
    if not rows or len(rows) < 2:
        return None
    target = 20240101000000
    best, bd = None, 1 << 62
    for r in rows[1:]:
        try: ts = int(r[1])
        except: continue
        d = abs(ts - target)
        if d < bd: bd, best = d, r[1]
    return best

# Rank order so the top candidates get their Wayback shot before any rate limit bites.
order = sorted(range(len(cands)), key=lambda i: -(cands[i]["scores"]["coast"]+cands[i]["scores"]["hero"]+cands[i]["scores"]["awards"]))

manifest = {}
log = []
for rank, i in enumerate(order):
    c = cands[i]; site = c.get("website"); id_ = slug(c["name"])
    rec = {"current": None, "wayback": None, "waybackUrl": None, "ogImage": None, "ogFile": None}
    if not site or "facebook.com" in site:
        log.append(f"SKIP  {c['name']} (no standalone site)"); manifest[id_] = rec; continue

    # og:image (cheap, always try)
    try:
        og = og_image(site)
        if og:
            rec["ogImage"] = og
            ogf = SHOTS / f"{id_}__og.img"
            if curl(og, out=ogf) and ogf.stat().st_size > 8000:
                rec["ogFile"] = ogf.name
    except Exception as e:
        log.append(f"  og fail {c['name']}: {e}")

    # current screenshot
    curp = SHOTS / f"{id_}__current.png"
    r = microlink_shot(site, curp)
    if r is True: rec["current"] = curp.name; log.append(f"OK    {c['name']} current")
    else: log.append(f"FAIL  {c['name']} current -> {r}")

    # wayback screenshot (only while we likely have quota — top 14 candidates)
    if rank < 14:
        ts = wayback_ts(site)
        if ts:
            wburl = f"https://web.archive.org/web/{ts}/{site}"
            rec["waybackUrl"] = wburl
            wbp = SHOTS / f"{id_}__wayback.png"
            r2 = microlink_shot(wburl, wbp)
            if r2 is True: rec["wayback"] = wbp.name; log.append(f"OK    {c['name']} wayback {ts}")
            else: log.append(f"FAIL  {c['name']} wayback -> {r2}")
        else:
            log.append(f"NONE  {c['name']} no 2023-24 wayback snapshot")
    manifest[id_] = rec
    print(f"[{rank+1}/{len(order)}] {c['name']}: cur={bool(rec['current'])} wb={bool(rec['wayback'])} og={bool(rec['ogFile'])}", flush=True)

(HERE / "shots_manifest.json").write_text(json.dumps(manifest, indent=1))
(HERE / "shoot2.log").write_text("\n".join(log))
print("\n".join(log))
print("DONE")
