#!/usr/bin/env python3
"""Daily skin rotator for a GitSkins profile README. Stdlib only.

Picks one template per day (deterministic date-hash), self-hosts its section
images clean (runner UA = no camo watermark), rewrites README.md to relative
paths, records the pick in .last-skin so consecutive days never repeat.

Usage:
  python3 daily_skin.py                    # today's skin
  python3 daily_skin.py --date 2026-12-20  # specific date (deterministic)
  python3 daily_skin.py --template wow     # force a template
  python3 daily_skin.py --interval weekly  # ISO-week granularity
  python3 daily_skin.py --list             # available skin ids
"""
import argparse, datetime as dt, hashlib, os, re, shutil, sys, urllib.request

ROOT      = os.path.dirname(os.path.abspath(__file__))
SKINS     = os.path.join(ROOT, "skins")
IMG_ROOT  = os.path.join(ROOT, "img")
LAST_FILE = os.path.join(ROOT, ".last-skin")
URL_RE    = re.compile(r'https://www\.gitskins\.com/api/[^\s"\')<>]+')

def sanitize(name):
    return re.sub(r"[^A-Za-z0-9._\-]+", "-", name).strip("-")[:80]

def fname(url):
    base  = url.split("/api/")[-1]
    path, _, q = base.partition("?")
    qs = dict(p.split("=", 1) for p in q.split("&") if "=" in p)
    bits = [path.rstrip("/").split("/")[-1]]
    bits += [f"{k}-{qs[k]}" for k in sorted(qs) if k not in ("v", "pv")]
    return sanitize("_".join(bits)) + ".svg"

def pick(ids, key, last):
    i = int(hashlib.sha256(key.encode()).hexdigest(), 16) % len(ids)
    if last and ids[i] == last:          # never repeat yesterday's skin
        i = (i + 1) % len(ids)
    return ids[i]

def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if len(data) < 100 or b"<svg" not in data[:400] and b"<?xml" not in data[:400]:
                raise ValueError("not an svg")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(data)
            return True
        except Exception as e:
            if attempt == 1:
                print(f"  ! {url} -> remote fallback ({e})")
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date"); ap.add_argument("--template")
    ap.add_argument("--interval", choices=["daily", "weekly"], default="daily")
    ap.add_argument("--list", action="store_true"); ap.add_argument("--no-prune", action="store_true")
    a = ap.parse_args()

    ids = sorted(f[:-3] for f in os.listdir(SKINS) if f.endswith(".md"))
    if not ids: sys.exit("no skins/ folder found next to this script")
    if a.list: print("\n".join(ids)); return

    today = dt.datetime.strptime(a.date, "%Y-%m-%d").date() if a.date else dt.datetime.now(dt.timezone.utc).date()
    iso = today.isocalendar()
    key  = f"{today.isoformat()}" if a.interval == "daily" else f"{iso.year}-W{iso.week:02d}"

    last = open(LAST_FILE).read().strip() if os.path.exists(LAST_FILE) else None
    tid  = a.template or pick(ids, key, last)
    if tid not in ids: sys.exit(f"unknown template {tid}")

    md = open(os.path.join(SKINS, f"{tid}.md")).read()
    urls = sorted(set(URL_RE.findall(md)))
    print(f"[{key}] skin -> {tid}  ({len(urls)} remote images)")

    mapping, folder = {}, os.path.join(IMG_ROOT, sanitize(tid))
    for u in urls:
        fn = fname(u)
        if download(u, os.path.join(folder, fn)):
            mapping[u] = f"img/{sanitize(tid)}/{fn}"
            mapping[u.replace("&", "&amp;")] = mapping[u]

    out = md
    for u in sorted(mapping, key=len, reverse=True):
        out = out.replace(u, mapping[u])
    open(os.path.join(ROOT, "README.md"), "w").write(out)
    open(LAST_FILE, "w").write(tid + "\n")

    if not a.no_prune and os.path.isdir(IMG_ROOT):   # keep only today's images
        for d in os.listdir(IMG_ROOT):
            if d != sanitize(tid): shutil.rmtree(os.path.join(IMG_ROOT, d), ignore_errors=True)

    n = sum(len(fs) for _, _, fs in os.walk(folder))
    print(f"done: README.md rewritten, {n} svgs in img/{sanitize(tid)}, .last-skin={tid}")

if __name__ == "__main__":
    main()
