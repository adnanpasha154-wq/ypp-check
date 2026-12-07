#!/usr/bin/env python3
"""ypp-check collector: read a YouTube channel's public data and measure template / repetition signals.

Usage:
    python collect.py <channel-url> [--out ypp_report] [--max 80] [--sample 8] [--no-captions] [--visual]

Needs Python 3.9+ and yt-dlp (pip install yt-dlp). Reads only public data. Never logs in.
Optional: Pillow (thumbnail sameness), ffmpeg (--visual contact sheets of each sampled video's opening).
Writes <out>/data.json, <out>/summary.md, <out>/thumbs/*.jpg and, with --visual, <out>/frames/*.jpg.

Every threshold below is a heuristic of this tool, NOT a YouTube number. YouTube publishes no thresholds.
"""
import argparse
import concurrent.futures
import io
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta
from difflib import SequenceMatcher

SENSITIVE = {
    "health": r"\b(health|doctor|disease|diabetes|cancer|weight ?loss|diet|cure|medicine|symptom|ilaj|dawa|bimari)\b",
    "finance": r"\b(stock|share market|trading|crypto|invest|mutual fund|loan|tax|sip|earn money|paisa kamao)\b",
    "legal": r"\b(law|legal|lawyer|court|ipc|section \d+|kanoon|vakil)\b",
    "politics": r"\b(election|modi|bjp|congress|politic|government scheme|sarkar|neta)\b",
}

# Text tells. Each is a reason to LOOK at the video, never a verdict on its own.
TELLS = {
    "credits_or_permission": r"(credits? ?(to|:)|footage (from|by|:)|clips? (from|by|used)|used with permission|courtesy of|all rights (go|belong|reserved to)|no copyright infringement|copyright disclaimer|fair use|section 107)",
    "compilation_or_recap": r"\b(compilation|best moments|funniest moments|full movie|movie explained|recap)\b",
    "dubbed_or_translated": r"\b(dubbed|hindi dub|translated|subtitled version)\b",
    "shock_or_distress": r"\b(you won'?t believe|shocking|horrifying|disturbing|heartbreaking|gone wrong|r\.i\.p|starving|begging for|in danger)\b",
    "kids_audience": r"\b(nursery|rhymes?|for kids|kids songs?|toddlers?|baby songs?|bedtime stor(y|ies)|bal geet|cartoon for kids|children'?s stor(y|ies))\b",
}
URL_RE = re.compile(r"https?://[^\s)>\]\"']+")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def ytdlp(args, timeout=600):
    cmd = [sys.executable, "-m", "yt_dlp", "--no-warnings", "--ignore-errors"] + args
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.stdout


def norm_channel(url):
    url = url.strip().rstrip("/")
    if not url.startswith("http"):
        url = "https://www.youtube.com/" + (url if url.startswith("@") else "@" + url)
    return re.sub(r"/(videos|shorts|streams|featured|about)$", "", url)


def flat_tab(base, tab, limit):
    out = ytdlp(["--flat-playlist", "-J", "--playlist-end", str(limit), f"{base}/{tab}"])
    try:
        return json.loads(out) or {}  # a missing tab (no Shorts, no videos) prints "null"
    except json.JSONDecodeError:
        return {}


def full_video(vid):
    out = ytdlp(["-J", "--skip-download", f"https://www.youtube.com/watch?v={vid}"], timeout=180)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {}


def opening_words(vid, workdir, n=25):
    """First n words of the auto/manual captions (any language), or ''."""
    ytdlp(["--skip-download", "--write-auto-subs", "--write-subs", "--sub-format", "vtt",
           "--sub-langs", "en.*,hi.*,en,hi", "-o", os.path.join(workdir, "%(id)s.%(ext)s"),
           f"https://www.youtube.com/watch?v={vid}"], timeout=180)
    files = sorted((f for f in os.listdir(workdir) if f.startswith(vid) and f.endswith(".vtt")),
                   key=lambda f: (0 if "-orig" in f else 1, f))
    for f in files:
        if True:
            txt = open(os.path.join(workdir, f), encoding="utf-8", errors="replace").read()
            seen, kept = set(), []
            for l in txt.splitlines():
                if not l.strip() or "-->" in l or l.startswith(("WEBVTT", "Kind:", "Language:")):
                    continue
                clean = " ".join(re.sub(r"<[^>]+>", "", l).split())
                if clean and clean not in seen:  # auto-captions repeat each line while rolling
                    seen.add(clean)
                    kept.append(clean)
            words = " ".join(kept).split()
            return " ".join(words[:n])
    return ""


def shape(title):
    t = title.lower()
    t = re.sub(r"\d+", "#", t)
    t = re.sub(r"[^\w#\sऀ-ॿ]", " ", t)  # keep Devanagari marks (matras)
    return " ".join(t.split())


def pair_stats(items, sim=lambda a, b: SequenceMatcher(None, a, b).ratio(), twin=0.8):
    """Mean pairwise similarity, share of items with a near-twin, and a per-item twin flag.
    Empty items never count as twins. ponytail: O(n^2) pairs, fine for a few hundred uploads."""
    idx = [i for i, x in enumerate(items) if x not in (None, "")]
    flags = [False] * len(items)
    if len(idx) < 2:
        return 0.0, 0.0, flags
    sims = []
    for n, a in enumerate(idx):
        for b in idx[n + 1:]:
            v = sim(items[a], items[b])
            sims.append(v)
            if v >= twin:
                flags[a] = flags[b] = True
    return round(statistics.mean(sims), 3), round(sum(flags) / len(idx), 3), flags


def dhash(jpg_bytes, center_9x16=False):
    """64-bit difference hash of a thumbnail, or None without Pillow. Shorts thumbnails are
    padded with a blurred copy at the sides, so only the centre 9:16 strip is hashed."""
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        im = Image.open(io.BytesIO(jpg_bytes)).convert("L")
    except Exception:  # not an image (error page, truncated download)
        return None
    if center_9x16:
        w, h = im.size
        cw = h * 9 // 16
        im = im.crop(((w - cw) // 2, 0, (w + cw) // 2, h))
    px = list(im.resize((9, 8)).getdata())
    return sum(1 << i for i in range(64) if px[(i // 8) * 9 + i % 8] > px[(i // 8) * 9 + i % 8 + 1])


def hash_sim(a, b):
    return 1 - bin(a ^ b).count("1") / 64  # 0.84 = at most 10 of 64 bits differ


def fetch(url, timeout=20):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.read()
    except Exception:
        return b""


def ffmpeg(args):
    """Run ffmpeg without reading stdin; give up after 120 s. Returns stdout bytes ('' on failure)."""
    try:
        return subprocess.run(["ffmpeg", "-nostdin", "-v", "error"] + args, capture_output=True, timeout=120).stdout
    except (subprocess.TimeoutExpired, OSError):
        return b""


def opening_sheet(vid, out_dir, seconds=60):
    """Save a 6x2 contact sheet spread over the first `seconds` and return
    (sheet path, share of 1-fps steps where the picture barely changes). Needs ffmpeg."""
    os.makedirs(out_dir, exist_ok=True)
    clip = os.path.join(out_dir, f"{vid}.mp4")
    ytdlp(["-f", "worst[height>=144][vcodec!=none]/worstvideo[height>=144]/worst", "--download-sections", f"*0-{seconds}",
           "-o", clip, "--force-overwrites", f"https://www.youtube.com/watch?v={vid}"], timeout=300)
    if not os.path.exists(clip):
        return None, None
    raw = ffmpeg(["-i", clip, "-vf", "fps=1,scale=32:18,format=gray", "-f", "rawvideo", "-"])
    frames = [raw[i:i + 576] for i in range(0, len(raw) - 575, 576)]
    sheet = os.path.join(out_dir, f"{vid}.jpg")
    every = max(1, len(frames)) / 12  # 12 frames spread over whatever length was downloaded
    ffmpeg(["-y", "-i", clip, "-vf", f"fps=1/{every:.3f},scale=-2:180,tile=6x2", "-frames:v", "1", sheet])
    os.remove(clip)
    steps = [sum(abs(x - y) for x, y in zip(f1, f2)) / 576 for f1, f2 in zip(frames, frames[1:])]
    still = round(sum(1 for d in steps if d < 2) / len(steps), 2) if steps else None
    return (sheet if os.path.exists(sheet) else None), still


def split_rate(uploads, flags, newest=10):
    """Flag rate in the newest `newest` uploads of each tab vs the older ones (for the improving-channel rule)."""
    new = [f for u, f in zip(uploads, flags) if u["order"] < newest]
    old = [f for u, f in zip(uploads, flags) if u["order"] >= newest]
    r = lambda xs: f"{sum(xs)}/{len(xs)}" if xs else "0/0"
    return {"newest": r(new), "older": r(old)}


def common_frame(titles):
    """Most frequent first-3-word and last-3-word frames."""
    heads, tails = {}, {}
    for t in titles:
        w = shape(t).split()
        if len(w) >= 4:
            heads[" ".join(w[:3])] = heads.get(" ".join(w[:3]), 0) + 1
            tails[" ".join(w[-3:])] = tails.get(" ".join(w[-3:]), 0) + 1
    top = lambda d: max(d.items(), key=lambda x: x[1]) if d else ("", 0)
    return top(heads), top(tails)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("channel")
    ap.add_argument("--out", default="ypp_report")
    ap.add_argument("--max", type=int, default=80, help="max uploads per tab to list")
    ap.add_argument("--sample", type=int, default=8, help="videos per focus group to open fully")
    ap.add_argument("--no-captions", action="store_true")
    ap.add_argument("--visual", action="store_true", help="contact sheet of each sampled video's first 60 s (needs ffmpeg)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    if a.visual and not shutil.which("ffmpeg"):
        print("ffmpeg not found, skipping --visual", flush=True)
        a.visual = False

    base = norm_channel(a.channel)
    os.makedirs(os.path.join(a.out, "thumbs"), exist_ok=True)
    capdir = os.path.join(a.out, "captions")
    os.makedirs(capdir, exist_ok=True)

    print(f"[1/4] Listing uploads of {base} ...", flush=True)
    meta, uploads = {}, []
    for tab in ("videos", "shorts"):
        d = flat_tab(base, tab, a.max)
        if d and not meta:
            meta = {k: d.get(k) for k in ("channel", "channel_id", "channel_url", "description", "channel_follower_count", "tags")}
        for e in d.get("entries") or []:
            if e and e.get("id"):
                uploads.append({"id": e["id"], "tab": tab, "order": sum(1 for u in uploads if u["tab"] == tab),
                                "title": e.get("title") or "",
                                "views": e.get("view_count") or 0, "duration": e.get("duration") or 0})
    if not uploads:
        sys.exit("No public uploads found. Check the channel link (use the @handle or /channel/UC... URL).")
    for u in uploads:  # Shorts often come back with no duration in the flat list
        if not u["duration"] and u["tab"] == "shorts":
            u["duration"] = 45
            u["duration_estimated"] = True

    # Focus groups (YouTube's published list). Watch time is private: proxy = views x duration.
    by_views = sorted(uploads, key=lambda u: -u["views"])
    newest = sorted(uploads, key=lambda u: u["order"])[: a.sample]  # each tab lists newest first; mix long and Shorts
    by_wt = sorted(uploads, key=lambda u: -(u["views"] * (u["duration"] or 30)))
    groups = {"most_viewed": by_views[: a.sample], "newest": newest, "watch_time_proxy": by_wt[: a.sample]}
    sample_ids = []
    # also open the 2nd newest long video and 5th newest Short: their dates answer YPP's activity rule
    activity_ids = [u["id"] for u in uploads if (u["tab"], u["order"]) in (("videos", 1), ("shorts", 4))]
    for u in [u for g in groups.values() for u in g] + [u for u in uploads if u["id"] in activity_ids]:
        if u["id"] not in sample_ids:
            sample_ids.append(u["id"])

    print(f"[2/4] Opening {len(sample_ids)} sampled videos (titles, descriptions, dates, thumbnails) ...", flush=True)
    full = {}
    for i, vid in enumerate(sample_ids, 1):
        v = full_video(vid)
        if not v:
            continue
        full[vid] = {"title": v.get("title", ""), "description": (v.get("description") or "")[:1500],
                     "upload_date": v.get("upload_date"), "duration": v.get("duration"),
                     "views": v.get("view_count"), "tags": (v.get("tags") or [])[:15],
                     "categories": v.get("categories"), "thumbnail": v.get("thumbnail"),
                     "timestamp": v.get("timestamp"), "age_limit": v.get("age_limit"),
                     "hashtags": len(re.findall(r"#\w+", v.get("description") or "")),
                     "links": sorted(set(URL_RE.findall(v.get("description") or "")))[:20]}
        th = v.get("thumbnail")
        if th:
            try:
                jpg = fetch(th)
                if jpg:
                    open(os.path.join(a.out, "thumbs", f"{i:02d}_{vid}.jpg"), "wb").write(jpg)
            except Exception:
                pass
        print(f"   {i}/{len(sample_ids)} {vid}", flush=True)

    for u in uploads:
        if u["id"] in full and full[u["id"]].get("duration"):
            u["duration"] = full[u["id"]]["duration"]
            u.pop("duration_estimated", None)

    print("[2b] Hashing every upload's thumbnail (needs Pillow; skipped without it) ...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        jpgs = list(ex.map(lambda u: fetch(f"https://i.ytimg.com/vi/{u['id']}/mqdefault.jpg"), uploads))
    for u, j in zip(uploads, jpgs):
        u["thumb_hash"] = dhash(j, u["tab"] == "shorts") if j else None

    sheets = {}
    if a.visual:
        print("[2c] Contact sheets of the first 60 s of sampled videos (ffmpeg) ...", flush=True)
        for vid in sample_ids[:12]:
            path, still = opening_sheet(vid, os.path.join(a.out, "frames"))
            if path:
                sheets[vid] = {"sheet": path, "still_share": still}
            print(f"   {vid} {'ok' if path else 'failed'}", flush=True)

    openings = {}
    if not a.no_captions:
        print("[3/4] Reading the first words of each sampled video (captions) ...", flush=True)
        for vid in sample_ids:
            openings[vid] = opening_words(vid, capdir)
    else:
        print("[3/4] Captions skipped.", flush=True)

    print("[4/4] Measuring repetition signals ...", flush=True)
    titles = [u["title"] for u in uploads]
    shapes = [shape(t) for t in titles]
    title_mean, title_twins, title_flags = pair_stats(shapes)
    (head, head_n), (tail, tail_n) = common_frame(titles)
    descs = [full[v]["description"] for v in full]
    desc_mean, desc_twins, _ = pair_stats(descs)
    opens = [o for o in openings.values() if o]
    open_mean, open_twins, _ = pair_stats(opens)
    thumbs = {}
    for tab in ("videos", "shorts"):
        us = [u for u in uploads if u["tab"] == tab]
        hs = [u.get("thumb_hash") for u in us]
        if sum(h is not None for h in hs) >= 3:
            m, share, fl = pair_stats(hs, hash_sim, 0.84)
            for u, f in zip(us, fl):
                u["thumb_twin"] = f
            thumbs[tab] = {"similarity_mean": m, "near_twin_share": share, **split_rate(us, fl),
                           "examples": [u["id"] for u, f in zip(us, fl) if f][:6]}
    for u, f in zip(uploads, title_flags):
        u["title_twin"] = f
    title_split = {tab: split_rate([u for u in uploads if u["tab"] == tab], [u["title_twin"] for u in uploads if u["tab"] == tab])
                   for tab in ("videos", "shorts") if any(u["tab"] == tab for u in uploads)}
    tells = {}
    for k, p in TELLS.items():
        hits = [vid for vid in full if re.search(p, (full[vid]["title"] + " " + full[vid]["description"]).lower())]
        hits += [u["id"] for u in uploads if u["id"] not in full and re.search(p, u["title"].lower())]
        if hits:
            tells[k] = {"videos": len(hits), "examples": hits[:5]}
    stamps = sorted(full[v]["timestamp"] for v in full if full[v].get("timestamp"))
    gaps = [b - c for c, b in zip(stamps, stamps[1:])]
    same_minute_uploads = sum(1 for g in gaps if g < 120)
    about = meta.get("description") or ""
    contacts = {"links": sorted(set(URL_RE.findall(about) + [l for v in full.values() for l in v["links"]]))[:40],
                "emails": sorted(set(EMAIL_RE.findall(about + " " + " ".join(descs))))[:10]}
    def cv(xs):
        return round(statistics.pstdev(xs) / statistics.mean(xs), 3) if len(xs) > 2 else None
    dur_cv = {tab: cv([u["duration"] for u in uploads if u["tab"] == tab and u["duration"] and not u.get("duration_estimated")])
              for tab in ("videos", "shorts")}

    dates = sorted(datetime.strptime(full[v]["upload_date"], "%Y%m%d") for v in full if full[v].get("upload_date"))
    cadence = None
    if dates:
        last = dates[-1]
        recent = [d for d in dates if d >= last - timedelta(days=30)]
        cadence = {"sampled_uploads_last_30d_of_sample": len(recent), "newest_upload": last.strftime("%Y-%m-%d")}
    # From 1 Feb 2027 a YPP channel counts as active with 2 long videos or 5 Shorts in 90 days (or the watch-hour /
    # Shorts-view alternatives public data can't see). Answer/12843009.
    since = (datetime.now() - timedelta(days=90)).strftime("%Y%m%d")
    activity = {f"{'2 long videos' if u['tab'] == 'videos' else '5 Shorts'} in last 90 days":
                (full[u["id"]]["upload_date"] >= since if full.get(u["id"], {}).get("upload_date") else "unknown")
                for u in uploads if u["id"] in activity_ids}

    text_blob = " ".join(titles + descs + [meta.get("description") or ""]).lower()
    sensitive = {k: sorted(set(m.group(0) for m in re.finditer(p, text_blob)))[:8] for k, p in SENSITIVE.items()}
    sensitive = {k: v for k, v in sensitive.items() if v}

    signals = {
        "uploads_listed": len(uploads),
        "long_videos": sum(1 for u in uploads if u["tab"] == "videos"),
        "shorts": sum(1 for u in uploads if u["tab"] == "shorts"),
        "title_similarity_mean": title_mean,
        "titles_with_near_twin_share": title_twins,
        "most_common_title_opening": [head, head_n],
        "most_common_title_ending": [tail, tail_n],
        "title_frame_share": round(max(head_n, tail_n) / len(titles), 3),
        "description_similarity_mean": desc_mean,
        "descriptions_with_near_twin_share": desc_twins,
        "opening_words_similarity_mean": open_mean if opens else None,
        "openings_with_near_twin_share": open_twins if opens else None,
        "duration_variation_cv": dur_cv,
        "cadence": cadence,
        "upload_activity_rule_2027": activity,
        "sensitive_topic_words": sensitive,
        "title_twins_newest_vs_older": title_split,
        "thumbnail_sameness": thumbs or "skipped (pip install pillow>=9)",
        "text_tells": tells,
        "max_hashtags_in_a_description": max((full[v]["hashtags"] for v in full), default=0),
        "age_restricted_sampled": sum(1 for v in full.values() if (v.get("age_limit") or 0) >= 18),
        "uploads_under_2_min_apart_in_sample": same_minute_uploads,
        "opening_contact_sheets": sheets or None,
    }
    data = {"channel": meta, "url": base, "focus_groups": {k: [u["id"] for u in g] for k, g in groups.items()},
            "uploads": uploads, "sampled": full, "openings": openings, "signals": signals, "contacts": contacts,
            "collected_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    json.dump(data, open(os.path.join(a.out, "data.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    flag = lambda v, warn, bad: "n/a" if v is None else ("HIGH" if v >= bad else "WATCH" if v >= warn else "ok")
    lines = [
        f"# ypp-check data: {meta.get('channel') or base}",
        f"Collected {data['collected_at']} from public data only. Heuristic flags, not YouTube's thresholds.",
        "",
        f"- Uploads listed: {len(uploads)} ({signals['long_videos']} long, {signals['shorts']} Shorts)",
        f"- Title similarity (numbers masked): mean {title_mean} [{flag(title_mean, .45, .6)}], near-twin share {title_twins} [{flag(title_twins, .3, .5)}]",
        f"- Most common title opening: '{head}' x{head_n} · ending: '{tail}' x{tail_n} (of {len(titles)}) → repeated-frame share {signals['title_frame_share']} [{flag(signals['title_frame_share'], .25, .5)}]",
        "  (a shared series word like the game's name is normal; a fixed sentence frame around a swapped topic is the template signal)",
        f"- Description similarity (sample): mean {desc_mean} [{flag(desc_mean, .5, .7)}], near-twin share {desc_twins}",
        f"- Opening-words similarity (captions): {signals['opening_words_similarity_mean']} [{flag(signals['opening_words_similarity_mean'], .45, .6)}]",
        f"- Duration variation (CV, low = all the same length) by format: {dur_cv}",
        f"- Cadence: {cadence}",
        f"- Upload activity (YPP activity rule from 1 Feb 2027; either one is enough, watch hours/Shorts views also count): {activity or 'too few uploads'}",
        f"- Sensitive-topic words found: {sensitive or 'none'}",
        f"- Title near-twins, newest 10 vs older (per format): {title_split}",
        f"- Thumbnail sameness (perceptual hash, near-twin = at most 10 of 64 bits differ): "
        + (", ".join(f"{t}: mean {v['similarity_mean']}, near-twin share {v['near_twin_share']} [{flag(v['near_twin_share'], .3, .5)}], newest {v['newest']} vs older {v['older']}"
                     for t, v in thumbs.items()) if thumbs else "skipped (pip install pillow>=9)"),
        "  (one brand layout is normal; the signal is the same picture with only the text swapped)",
        f"- Text tells (look at these videos, not verdicts): {tells or 'none'}",
        f"- Most hashtags in one description: {signals['max_hashtags_in_a_description']} (YouTube ignores all hashtags past 60; long tag lists can read as spam)",
        f"- Age-restricted videos in sample: {signals['age_restricted_sampled']} · sampled uploads under 2 min apart: {same_minute_uploads}",
        f"- Opening contact sheets (12 frames from the first 60 s; still_share = share of seconds with almost no change): "
        + (", ".join(f"{os.path.basename(v['sheet'])} still {v['still_share']}" for v in sheets.values()) if sheets else "not made (needs --visual and ffmpeg)"),
        f"- Links/emails found (About + sampled descriptions): {len(contacts['links'])} links, {len(contacts['emails'])} emails (for compare.py only; never put emails in the report)",
        "",
        "## Focus groups (YouTube's published review areas)",
    ]
    for k, g in groups.items():
        lines.append(f"### {'newest of each format' if k == 'newest' else k}")
        for u in g:
            d = f"~{u['duration']}s (est.)" if u.get("duration_estimated") else f"{u['duration']}s"
            lines.append(f"- [{u['tab']}] {u['title']} · {u['views']} views · {d} · https://youtu.be/{u['id']}")
    lines += ["", "## Channel About", (meta.get("description") or "(empty)")[:1200], "",
              f"Thumbnails: {os.path.join(a.out, 'thumbs')}"]
    open(os.path.join(a.out, "summary.md"), "w", encoding="utf-8").write("\n".join(lines))
    print(f"Done. Read {os.path.join(a.out, 'summary.md')} and data.json; thumbnails in {os.path.join(a.out, 'thumbs')}")


if __name__ == "__main__":
    main()
