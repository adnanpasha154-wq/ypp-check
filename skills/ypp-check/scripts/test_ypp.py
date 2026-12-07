"""Self-check for the collector helpers and compare.py. Run: python test_ypp.py (no network)."""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import dhash, hash_sim, pair_stats, split_rate, shape  # noqa: E402
from compare import network  # noqa: E402

# pair_stats: empty items never twin; flags line up with input
m, share, flags = pair_stats(["a b c", "a b c", "x y z", ""])
assert flags == [True, True, False, False] and share == round(2 / 3, 3)

# titles: numbers masked, so "Part 1"/"Part 2" share a shape
assert shape("Top 10 Facts!") == shape("Top 7 facts")

# split_rate: newest-10 vs older by each upload's order in its tab
ups = [{"order": i} for i in range(15)]
assert split_rate(ups, [i < 3 for i in range(15)]) == {"newest": "3/10", "older": "0/5"}

# dhash: same picture with a different caption strip stays close; a different picture does not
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

    a, b, c = dhash(jpg((200, 30, 30), "AGE 0")), dhash(jpg((200, 30, 30), "AGE 9")), dhash(jpg((30, 30, 200), ""))
    assert hash_sim(a, b) >= 0.84, hash_sim(a, b)
    im = Image.new("RGB", (320, 180))
    ImageDraw.Draw(im).rectangle((0, 0, 60, 180), fill=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    assert dhash(buf.getvalue()) != dhash(buf.getvalue(), center_9x16=True)
except ImportError:
    print("Pillow missing: thumbnail hash not tested")


# network: two channels sharing a template, a description line and a link → flagged
def chan(name, cid, ts):
    return {"_name": name, "channel": {"channel": name, "channel_id": cid, "description": "Stories about heroes, made with care."},
            "uploads": [{"id": f"{cid}{i}", "title": f"If You Were Born as Hero {i}", "thumb_hash": 2 ** 40 + i} for i in range(5)],
            "sampled": {f"{cid}0": {"description": "Business enquiries: hello@example.com\nAll stories are fiction, any resemblance is chance",
                                    "timestamp": ts}},
            "contacts": {"links": ["https://t.me/samegroup"], "emails": ["hello@example.com"]}}


out = "\n".join(network(chan("A", "UCa", 1_700_000_000), chan("B", "UCb", 1_700_000_300)))
assert out.splitlines()[1].startswith("6 of 6"), out
out = "\n".join(network(chan("A", "UCa", 0), {**chan("C", "UCc", 99_999_999), "uploads": [], "sampled": {}, "contacts": {},
                                              "channel": {"channel": "C", "description": "Cooking"}}))
assert out.splitlines()[1].startswith("0 of 6"), out
print("ok")

# text tells: "rip" as a verb in a game title is not a death tell
import re  # noqa: E402
from collect import TELLS  # noqa: E402
assert re.search(TELLS["shock_or_distress"], "r.i.p lucia") and not re.search(TELLS["shock_or_distress"], "this truck can rip atms out")
print("tells ok")
