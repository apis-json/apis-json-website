#!/usr/bin/env python3
"""
Weekly showcase update: put the adopters the weekly APIs.json probe found on the home page.

Runs after `engine/probe-apisjson.py --recycle` in the weekly build (_nightly/nightly.sh).
The probe finds every catalog host serving an APIs.json that passes its fake-success control
(verdict "published"). This turns those hits into showcase tiles with the same rules a human
applied by hand on 2026-12-18:

  1. Skip hosts already listed (by registrable domain, including also_at aliases), hosts on
     shared platforms (they are not the provider's own domain), and our own sites.
  2. One tile per company: several product subdomains of one domain become one candidate.
  3. Verify and fetch logos with verify-showcase.py, which also re-checks every listed entry
     (an entry that stops answering is hidden but kept, with its history).
  4. Curate new tiles only. A wide social-card image (wider than 1.5:1) is swapped for the
     site's own square icon (at least 64px, or an SVG with no <text>). A tile still showing a
     generated lettermark, or a social card with no icon to swap in, is removed: the wall
     shows real logos only.
  5. With --publish, commit _data/showcase.yaml and images/showcase/ alone, and push.

Usage:
  python3 scripts/weekly-showcase.py              # dry run: report what would change
  python3 scripts/weekly-showcase.py --publish    # write, commit and push
"""

import argparse
import datetime
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import concurrent.futures as cf

import yaml

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(SITE, "_data", "showcase.yaml")
IMAGES = os.path.join(SITE, "images", "showcase")
PROBE = os.environ.get("APISJSON_PROBE", os.path.expanduser("~/GitHub/engine/apisjson-probe.jsonl"))
UA = "Mozilla/5.0 (Macintosh) APIs.json-Showcase-Verifier/1.0 (+https://apisjson.org)"

# Not anyone's own domain, or our own: an index here is not a provider's adoption.
PLATFORM = ("github.io", "githubusercontent.com", "vercel.app", "netlify.app", "workers.dev",
            "pages.dev", "herokuapp.com", "railway.app", "onrender.com", "chatgpt.site",
            "webflow.io", "framer.app", "notion.site", "web.app", "firebaseapp.com",
            "apievangelist.com", "apisjson.org", "apis.io")


def log(*a):
    print(*a, flush=True)


def reg(host):
    h = (host or "").lower()
    return h[4:] if h.startswith("www.") else h


def base(host):
    """Registrable domain, approximately: enough to fold product subdomains into one company."""
    parts = reg(host).split(".")
    if len(parts) > 2 and parts[-2] in ("co", "com", "org", "net", "gov", "ac", "edu"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def load():
    return [e for e in (yaml.safe_load(open(DATA)) or []) if isinstance(e, dict)]


def save(entries):
    with open(DATA, "w") as f:
        f.write("---\n")
        yaml.safe_dump(entries, f, sort_keys=False, allow_unicode=True, width=100)


def candidates(entries):
    listed = set()
    for e in entries:
        alts = e.get("also_at") or []
        for u in [e.get("url")] + (alts if isinstance(alts, list) else [alts]):
            if u:
                listed.add(base(urllib.parse.urlparse(u).hostname or ""))
    out = {}
    if not os.path.exists(PROBE):
        log(f"! no probe results at {PROBE}")
        return []
    for line in open(PROBE):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        hits = [h for h in r.get("hits") or [] if h.get("verdict") == "published"]
        if not hits:
            continue
        host = urllib.parse.urlparse(r["host"]).hostname or ""
        b = base(host)
        if b in listed or any(reg(host) == p or reg(host).endswith("." + p) for p in PLATFORM):
            continue
        paths = [h["path"] for h in hits]
        path = "/.well-known/apis.json" if "/.well-known/apis.json" in paths else paths[0]
        best = max(hits, key=lambda h: h.get("api_count") or 0)
        cand = {"host": f"https://{host}", "providers": r.get("providers") or ["probe"],
                "hits": [{"path": path, "api_count": best.get("api_count") or 0,
                          "name": best.get("name")}]}
        # One tile per company: keep the subdomain with the most APIs (the root, on a tie).
        prev = out.get(b)
        if prev is None or (cand["hits"][0]["api_count"], -len(host)) > (prev["hits"][0]["api_count"], -len(urllib.parse.urlparse(prev["host"]).hostname)):
            out[b] = cand
    return list(out.values())


def fetch(u):
    try:
        return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=15).read()
    except Exception:
        return b""


def square_icon(site_url):
    """The site's own square icon: (extension, bytes), or None."""
    from PIL import Image
    p = urllib.parse.urlparse(site_url)
    root = f"{p.scheme}://{p.hostname}/"
    page = fetch(root).decode("utf-8", "replace")
    found = []
    for tag in re.findall(r"<link[^>]+>", page, re.I):
        rel = re.search(r'rel=["\']([^"\']+)', tag, re.I)
        href = re.search(r'href=["\']([^"\']+)', tag, re.I)
        if rel and href and "icon" in rel.group(1).lower():
            size = re.search(r'sizes=["\'](\d+)', tag)
            rank = int(size.group(1)) if size else (180 if "apple" in rel.group(1).lower() else 32)
            found.append((rank, urllib.parse.urljoin(root, href.group(1))))
    found.append((180, urllib.parse.urljoin(root, "/apple-touch-icon.png")))
    for _, u in sorted(found, reverse=True):
        b = fetch(u)
        if not b:
            continue
        head = b[:2000].lstrip()
        if u.lower().split("?")[0].endswith(".svg") or head.startswith((b"<svg", b"<?xml")):
            if b"<svg" in head and b"<text" not in b:
                return "svg", b
            continue
        try:
            im = Image.open(io.BytesIO(b))
            w, h = im.size
            if 0.8 <= w / h <= 1.25 and min(w, h) >= 64:
                im = im.convert("RGBA")
                im.thumbnail((256, 256))
                buf = io.BytesIO()
                im.save(buf, "PNG")
                return "png", buf.getvalue()
        except Exception:
            continue
    return None


def is_lettermark(path):
    return path.endswith(".svg") and b"<text" in open(path, "rb").read()


def is_wide(path):
    from PIL import Image
    if path.endswith(".svg"):
        return False
    try:
        im = Image.open(path)
        return im.width / im.height > 1.5
    except Exception:
        return True


def tidy(name):
    n = str(name or "").strip()
    for suf in (" API catalogue", " API Index", " Developer APIs", " Public APIs", " public APIs", " APIs", " API"):
        if n.endswith(suf) and len(n) > len(suf) + 2:
            return n[: -len(suf)]
    return n


def git(*args):
    return subprocess.run(["git", "-C", SITE, *args], capture_output=True, text=True, check=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true", help="write, commit and push")
    args = ap.parse_args()

    if args.publish:
        if git("status", "--porcelain", "--", "_data/showcase.yaml", "images/showcase"):
            log("! showcase files have uncommitted changes; refusing to publish over them")
            sys.exit(1)
        git("pull", "-q", "--ff-only", "origin", "master")

    before = load()
    seen = {e.get("identifier") for e in before}
    live_before = sum(1 for e in before if e.get("status") == "live")
    cands = candidates(before)
    log(f"probe: {len(cands)} new candidate companies")

    snapshot = open(DATA).read()
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cands, f)
        ingest = f.name
    # Verifies every listed entry as well as the candidates, and fetches their logos.
    r = subprocess.run([sys.executable, os.path.join(SITE, "scripts", "verify-showcase.py"),
                        "--from-probe", ingest, "--images", "--write"],
                       capture_output=True, text=True, cwd=SITE)
    os.unlink(ingest)
    tail = [l for l in r.stdout.splitlines() if "live ·" in l or "rejected" in l]
    log("verify: " + (" | ".join(tail) or r.stdout[-300:]))
    if r.returncode != 0:
        log(r.stderr[-1000:])
        open(DATA, "w").write(snapshot)
        sys.exit(1)

    entries = load()
    new = [e for e in entries if e.get("identifier") not in seen]

    def curate(e):
        img = e.get("image")
        path = os.path.join(SITE, img.lstrip("/")) if img else None
        if not path or not os.path.exists(path) or is_lettermark(path):
            return e, "cut", "no logo"
        if is_wide(path):
            icon = square_icon(e["url"])
            if not icon:
                return e, "cut", "social card, no square icon"
            ext, data = icon
            new_path = os.path.join(IMAGES, f"{e['identifier']}.{ext}")
            if os.path.abspath(new_path) != os.path.abspath(path):
                os.remove(path)
            open(new_path, "wb").write(data)
            e["image"] = f"/images/showcase/{e['identifier']}.{ext}"
            return e, "keep", "icon swapped"
        return e, "keep", ""

    today = datetime.date.today().isoformat()
    cut = []
    with cf.ThreadPoolExecutor(16) as ex:
        for e, verdict, why in ex.map(curate, new):
            if verdict == "cut":
                cut.append((e["identifier"], why))
                img = e.get("image")
                if img and os.path.exists(os.path.join(SITE, img.lstrip("/"))):
                    os.remove(os.path.join(SITE, img.lstrip("/")))
            else:
                e.update(name=tidy(e.get("name")), found_by="probe", added=today)
    cut_ids = {i for i, _ in cut}
    entries = [e for e in entries if e.get("identifier") not in cut_ids]
    save(entries)

    added = [e["name"] for e in entries if e.get("identifier") not in seen]
    live_after = sum(1 for e in entries if e.get("status") == "live")
    hidden = [e["name"] for e in entries
              if e.get("identifier") in seen and e.get("status") != "live"
              and next((b for b in before if b.get("identifier") == e["identifier"]), {}).get("status") == "live"]
    log(f"live {live_before} -> {live_after} | added {len(added)} | cut {len(cut)} | newly hidden {len(hidden)}")
    for name in added:
        log(f"  + {name}")
    for i, why in cut:
        log(f"  - {i} ({why})")
    for name in hidden:
        log(f"  ~ {name} (stopped answering; hidden, history kept)")

    if not args.publish:
        open(DATA, "w").write(snapshot)
        for e in entries:
            if e.get("identifier") not in seen and e.get("image"):
                p = os.path.join(SITE, e["image"].lstrip("/"))
                if os.path.exists(p) and not git("ls-files", "--", p):
                    os.remove(p)
        log("(dry run: showcase restored; pass --publish to write, commit and push)")
        return

    if not git("status", "--porcelain", "--", "_data/showcase.yaml", "images/showcase"):
        log("no change to publish")
        return
    git("add", "--", "_data/showcase.yaml", "images/showcase")
    git("commit", "-q", "-m",
        f"Weekly showcase update: {live_before} -> {live_after} live APIs.json adopters\n\n"
        f"Added {len(added)} from the weekly probe, cut {len(cut)} with no usable logo, "
        f"{len(hidden)} listed entries stopped answering and are hidden.\n\n"
        "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    git("push", "-q", "origin", "HEAD:master")
    log(f"published {git('log', '-1', '--format=%h')}")


if __name__ == "__main__":
    main()
