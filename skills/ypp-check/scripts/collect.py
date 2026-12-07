#!/usr/bin/env python3
"""ypp-check collector: read a YouTube channel's public data and measure template / repetition signals.

Usage:
    python collect.py <channel-url> [--out ypp_report] [--max 80] [--sample 8] [--no-captions]

Needs Python 3.9+ and yt-dlp (pip install yt-dlp). Reads only public data. Never logs in.
Writes <out>/data.json, <out>/summary.md and <out>/thumbs/*.jpg.

Every threshold below is a heuristic of this tool, NOT a YouTube number. YouTube publishes no thresholds.
"""
import argparse
import json
import os
import re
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
        return json.loads(out)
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
    t = re.sub(r"[^\w#\s]", " ", t)
    return " ".join(t.split())


def pair_stats(items):
    """Mean pairwise similarity and share of items that have a near-twin (>= 0.8)."""
    items = [i for i in items if i]
    if len(items) < 2:
        return 0.0, 0.0
    sims, twins = [], set()
    for a in range(len(items)):
        for b in range(a + 1, len(items)):
            s = SequenceMatcher(None, items[a], items[b]).ratio()
            sims.append(s)
            if s >= 0.8:
                twins.update((a, b))
    return round(statistics.mean(sims), 3), round(len(twins) / len(items), 3)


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
    a = ap.parse_args()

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
    newest = uploads[: a.sample]  # tabs list newest first
    by_wt = sorted(uploads, key=lambda u: -(u["views"] * (u["duration"] or 30)))
    groups = {"most_viewed": by_views[: a.sample], "newest": newest, "watch_time_proxy": by_wt[: a.sample]}
    sample_ids = []
    for g in groups.values():
        for u in g:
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
                     "categories": v.get("categories"), "thumbnail": v.get("thumbnail")}
        th = v.get("thumbnail")
        if th:
            try:
                urllib.request.urlretrieve(th, os.path.join(a.out, "thumbs", f"{i:02d}_{vid}.jpg"))
            except Exception:
                pass
        print(f"   {i}/{len(sample_ids)} {vid}", flush=True)

    for u in uploads:
        if u["id"] in full and full[u["id"]].get("duration"):
            u["duration"] = full[u["id"]]["duration"]
            u.pop("duration_estimated", None)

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
    title_mean, title_twins = pair_stats(shapes)
    (head, head_n), (tail, tail_n) = common_frame(titles)
    descs = [full[v]["description"] for v in full]
    desc_mean, desc_twins = pair_stats(descs)
    opens = [o for o in openings.values() if o]
    open_mean, open_twins = pair_stats(opens)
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
        "sensitive_topic_words": sensitive,
    }
    data = {"channel": meta, "url": base, "focus_groups": {k: [u["id"] for u in g] for k, g in groups.items()},
            "uploads": uploads, "sampled": full, "openings": openings, "signals": signals,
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
        f"- Sensitive-topic words found: {sensitive or 'none'}",
        "",
        "## Focus groups (YouTube's published review areas)",
    ]
    for k, g in groups.items():
        lines.append(f"### {k}")
        for u in g:
            d = f"~{u['duration']}s (est.)" if u.get("duration_estimated") else f"{u['duration']}s"
            lines.append(f"- [{u['tab']}] {u['title']} · {u['views']} views · {d} · https://youtu.be/{u['id']}")
    lines += ["", "## Channel About", (meta.get("description") or "(empty)")[:1200], "",
              f"Thumbnails: {os.path.join(a.out, 'thumbs')}"]
    open(os.path.join(a.out, "summary.md"), "w", encoding="utf-8").write("\n".join(lines))
    print(f"Done. Read {os.path.join(a.out, 'summary.md')} and data.json; thumbnails in {os.path.join(a.out, 'thumbs')}")


if __name__ == "__main__":
    main()
