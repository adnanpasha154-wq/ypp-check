"""Self-check for the collector helpers and compare.py. Run: python test_ypp.py (no network)."""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import TELLS, dhash, hash_sim, pair_stats, shape, split_rate  # noqa: E402
from compare import network  # noqa: E402

# pair_stats: empty items never twin; flags line up with input
m, share, flags = pair_stats(["a b c", "a b c", "x y z", ""])
assert flags == [True, True, False, False] and share == round(2 / 3, 3)

# titles: numbers masked, so "Part 1"/"Part 2" share a shape
assert shape("Top 10 Facts!") == shape("Top 7 facts")
# Hindi: vowel signs (matras) must survive, or Hindi titles lose their letters
assert "ु" in shape("अगर आप हनुमान होते") and shape("अगर आप हनुमान होते") != shape("अगर आप शिवाजी होते")

# split_rate: newest-10 vs older by each upload's order in its tab
ups = [{"order": i} for i in range(15)]
assert split_rate(ups, [i < 3 for i in range(15)]) == {"newest": "3/10", "older": "0/5"}

# dhash: same picture with a different caption stays close; Shorts crop changes the hash; junk bytes → None
try:
    from PIL import Image, ImageDraw

    def jpg(color, text):
        im = Image.new("RGB", (320, 180), color)
        d = ImageDraw.Draw(im)
        d.ellipse((100, 40, 220, 160), fill=(255, 255, 255))
        d.text((10, 5), text, fill=(0, 0, 0))
        b = io.BytesIO()
        im.save(b, "JPEG")
        return b.getvalue()

    a, b = dhash(jpg((200, 30, 30), "AGE 0")), dhash(jpg((200, 30, 30), "AGE 9"))
    assert hash_sim(a, b) >= 0.84, hash_sim(a, b)
    im = Image.new("RGB", (320, 180))
    ImageDraw.Draw(im).rectangle((0, 0, 60, 180), fill=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    assert dhash(buf.getvalue()) != dhash(buf.getvalue(), center_9x16=True)
    assert dhash(b"<html>not an image</html>") is None
except ImportError:
    print("Pillow missing: thumbnail hash not tested")


# network: a shared template, description line and link → flagged;
# boilerplate lines, generic links and single coincidences are not
def chan(name, cid, ts):
    desc = "\n".join(["Business enquiries: hello@example.com", "All stories are fiction, any resemblance is chance",
                      "Music by Kevin MacLeod, licensed under Creative Commons"])
    return {"_name": name, "channel": {"channel": name, "channel_id": cid, "description": "Stories about heroes, made with care."},
            "uploads": [{"id": f"{cid}{i}", "tab": "videos", "title": f"If You Were Born as Hero {i}", "thumb_hash": 2 ** 40 + i}
                        for i in range(5)],
            "sampled": {f"{cid}{i}": {"description": desc, "timestamp": ts + i * 86400} for i in range(3)},
            "contacts": {"links": ["https://t.me/samegroup", "https://pixabay.com/music/x", "https://example.org/"],
                         "emails": ["hello@example.com"]}}


out = "\n".join(network(chan("A", "UCa", 1_700_000_000), chan("B", "UCb", 1_700_000_300)))
assert out.splitlines()[1].startswith("6 of 6"), out
assert "music by" not in out.lower() and "pixabay" not in out and "example.org" not in out, out
one = chan("D", "UCd", 1_700_000_000)
one["sampled"] = dict(list(one["sampled"].items())[:1])  # a single same-time upload is a coincidence
one["uploads"] = [dict(u, tab="shorts") for u in one["uploads"]]  # Shorts vs long thumbnails are never compared
assert "within 10 minutes" not in "\n".join(network(chan("A", "UCa", 1_700_000_000), one))
assert "thumbnails" not in "\n".join(network(chan("A", "UCa", 1_700_000_000), one))
out = "\n".join(network(chan("A", "UCa", 0), {**chan("C", "UCc", 99_999_999), "uploads": [], "sampled": {}, "contacts": {},
                                              "channel": {"channel": "C", "description": "Cooking"}}))
assert out.splitlines()[1].startswith("0 of 6"), out

# warning words: verbs and story words are not death/shock tells
assert re.search(TELLS["shock_or_distress"], "r.i.p lucia")
for t in ("this truck can rip atms out", "the hero died saving the city", "tragic backstory explained"):
    assert not re.search(TELLS["shock_or_distress"], t), t
print("ok")
