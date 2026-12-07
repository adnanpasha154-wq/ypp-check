#!/usr/bin/env python3
"""ypp-check compare: read two or more collect.py runs.

    python compare.py <run-dir-or-data.json> <run-dir-or-data.json> [...] [--out compare.md]

- Two runs of the SAME channel → before/after table (did the fixes move the numbers?).
- Runs of DIFFERENT channels → network signals: the same thumbnail, description lines, links or
  emails, title template, or uploads minutes apart. YouTube can act on "all or any of your accounts".

Public data only. Every match is a reason to look, not proof that channels are linked.
"""
import argparse
import json
import os
import re
import sys
from difflib import SequenceMatcher

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import hash_sim, shape  # noqa: E402

from urllib.parse import urlparse

# Lines and links many unrelated channels share: music credits, licences, subscribe asks.
BOILERPLATE = re.compile(r"(credit|subscribe|copyright|fair use|disclaimer|licen[cs]e|music by|footage|courtesy|all rights)", re.I)
COMMON_HOSTS = ("youtube.com", "youtu.be", "pixabay.com", "incompetech.com", "creativecommons.org", "pexels.com",
                "unsplash.com", "epidemicsound.com", "bensound.com")


def specific_link(url):
    """Only links with a path on a non-generic host say anything about who runs a channel."""
    u = urlparse(url)
    host = u.netloc.lower().removeprefix("www.")
    return u.path.strip("/") != "" and not any(host == h or host.endswith("." + h) for h in COMMON_HOSTS)


def load(p):
    p = os.path.join(p, "data.json") if os.path.isdir(p) else p
    d = json.load(open(p, encoding="utf-8"))
    d["_name"] = d["channel"].get("channel") or d["url"]
    return d


def key_numbers(d):
    s = d["signals"]
    row = {
        "uploads listed": s["uploads_listed"],
        "title similarity (mean)": s["title_similarity_mean"],
        "titles with a near-twin": s["titles_with_near_twin_share"],
        "repeated title frame share": s["title_frame_share"],
        "description similarity (mean)": s["description_similarity_mean"],
        "opening-words similarity": s["opening_words_similarity_mean"],
    }
    ts = s.get("thumbnail_sameness")
    for tab, t in (ts.items() if isinstance(ts, dict) else []):
        row[f"thumbnails with a near-twin ({tab})"] = t["near_twin_share"]
    for k, v in (s.get("text_tells") or {}).items():
        row[f"text tell: {k}"] = v["videos"]
    return row


def before_after(runs):
    runs = sorted(runs, key=lambda d: d["collected_at"])
    a, b = key_numbers(runs[0]), key_numbers(runs[-1])
    out = [f"## Before / after: {runs[-1]['_name']} ({runs[0]['collected_at']} → {runs[-1]['collected_at']})",
           "| Signal | Before | After | |", "|---|---|---|---|"]
    for k in dict.fromkeys(list(a) + list(b)):
        x, y = a.get(k), b.get(k)
        step = 1 if isinstance(x, int) and isinstance(y, int) else 0.05  # ignore noise below this
        arrow = "" if x is None or y is None or abs(y - x) < step else ("lower ✅" if y < x else "higher ⚠️")
        if k == "uploads listed":
            arrow = ""
        out.append(f"| {k} | {x if x is not None else '–'} | {y if y is not None else '–'} | {arrow} |")
    out.append("\nLower sameness is better. Changing only titles or thumbnails moves these numbers but not what a reviewer sees. The videos have to change.")
    return out


def desc_lines(d):
    return {" ".join(l.lower().split()) for v in d["sampled"].values() for l in v["description"].splitlines()
            if len(l.strip()) >= 25 and not BOILERPLATE.search(l)}


def network(a, b):
    out = [f"## {a['_name']} ↔ {b['_name']}"]
    hits = 0
    ha = [(u["id"], u["tab"], u["thumb_hash"]) for u in a["uploads"] if u.get("thumb_hash") is not None]
    hb = [(u["id"], u["tab"], u["thumb_hash"]) for u in b["uploads"] if u.get("thumb_hash") is not None]
    same_thumb = [(x, y) for x, tx, p in ha for y, ty, q in hb if tx == ty and hash_sim(p, q) >= 0.84]
    if len(same_thumb) >= 3:
        hits += 1
        out.append(f"- Near-identical thumbnails: {len(same_thumb)} pairs, e.g. "
                   + ", ".join(f"youtu.be/{x} ≈ youtu.be/{y}" for x, y in same_thumb[:3]))
    shared = sorted(desc_lines(a) & desc_lines(b))
    if shared:
        hits += 1
        out.append(f"- Shared description lines ({len(shared)}): " + " · ".join(f"“{l[:80]}”" for l in shared[:4]))
    ca, cb = a.get("contacts") or {}, b.get("contacts") or {}
    links = sorted(l for l in set(ca.get("links", [])) & set(cb.get("links", [])) if specific_link(l))
    mails = sorted(set(ca.get("emails", [])) & set(cb.get("emails", [])))
    if links or mails:
        hits += 1
        out.append(f"- Same links or emails: {', '.join(mails + links[:6])}")
    ta = [shape(u["title"]) for u in a["uploads"]]
    tb = [shape(u["title"]) for u in b["uploads"]]
    twins = sum(1 for x in ta if any(SequenceMatcher(None, x, y).ratio() >= 0.8 for y in tb))
    if ta and twins / len(ta) >= 0.2:
        hits += 1
        out.append(f"- Same title template: {twins} of {len(ta)} titles of {a['_name']} have a near-twin on {b['_name']}")
    sa = [v["timestamp"] for v in a["sampled"].values() if v.get("timestamp")]
    sb = [v["timestamp"] for v in b["sampled"].values() if v.get("timestamp")]
    close = sum(1 for x in sa for y in sb if abs(x - y) <= 600)
    if close >= 3:
        hits += 1
        out.append(f"- Uploads within 10 minutes of each other: {close} pairs (sampled videos only)")
    about = SequenceMatcher(None, a["channel"].get("description") or "", b["channel"].get("description") or "").ratio()
    if about >= 0.6:
        hits += 1
        out.append(f"- About sections {about:.0%} alike")
    out.insert(1, f"{hits} of 6 shared signals found." + (" Worth a look." if hits >= 2 else ""))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    runs = [load(p) for p in a.runs]
    by_id = {}
    for d in runs:
        by_id.setdefault(d["channel"].get("channel_id") or d["_name"], []).append(d)
    lines = ["# ypp-check compare", "Public data only. Experimental: a match is a reason to look, not proof.", ""]
    for group in by_id.values():
        if len(group) > 1:
            lines += before_after(group) + [""]
    latest = [max(g, key=lambda d: d["collected_at"]) for g in by_id.values()]
    for i in range(len(latest)):
        for j in range(i + 1, len(latest)):
            if latest[i]["_name"] == latest[j]["_name"]:  # same channel without a channel_id: not a network
                continue
            lines += network(latest[i], latest[j]) + [""]
    text = "\n".join(lines)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    print(text)


if __name__ == "__main__":
    main()
