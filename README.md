# ypp-check

**Check your YouTube channel for monetization risk before YouTube's reviewer does.** A free Claude Code skill, built for AI and faceless channels.

AI channels are losing monetization, and YouTube's reason is almost never "you used AI". It is usually one of these:
- **template content:** every video has the same hook, voice and structure, and only the topic changes
- **reused content:** clips or footage with no real commentary
- **an AI host giving health, finance, legal or political advice**

This skill reads your channel's public data the way YouTube says its reviewers look at a channel. It then shows you where you could get flagged, with evidence and fixes.

> Not affiliated with YouTube. No guarantee of monetization. It flags risks early; it does not decide anything.

## What you get
A one-page report (HTML) with:
- **A demonetization risk score from 0 to 100,** where the worst policy problem sets the score. Under 30 is low, 30–59 medium, 60+ high.
- **The 6 areas YouTube says its reviewers focus on:** main theme, most viewed videos, newest videos, biggest watch time, titles/thumbnails/descriptions, and the About section.
- **Every policy section checked against the live YouTube policy page:** generic or repetitive, reused, off-putting, and AI personas on sensitive topics. Each failed section shows up to 3 proof videos, the exact policy line, and the fix.
- **What your channel already does well,** and the 4 things to fix first.
- **A checklist public data can't see:** channel access, licences, the AI label, and proof files.
- **What to do if you get a warning:** 7 days to appeal a "scheduled for suspension" notice, then 21 / 90 days after a suspension.
- **Several channels at once:** it flags channels that look like one network (near-identical thumbnails, shared description lines, links or emails, the same title template, uploads minutes apart). That is how one bad channel can take the others down.
- **It looks at the videos, not just the titles:** every upload's thumbnail is compared by picture (catches "same image, only the text changed"), and with `--visual` Claude sees 12 frames from the first minute of each sampled video, so it can tell your own visuals from trailers, TV clips, stock footage or a still-image slideshow.
- **Re-check later and see progress:** run it again after you change your videos; the report shows a before/after table, and whether your newest 10 videos are better than the older ones.
- **In your language:** the report is written in the language you ask in, including Hindi and Hinglish.

It never flags a channel just for using AI or uploading often. It never suggests ways to hide from detection; every fix changes the videos or shows who makes them.

## Install
Requirements:
- [Claude Code](https://claude.com/claude-code) (needs a paid Claude plan, Pro or higher, or an API key; the skill itself is free and open source)
- Python 3.9+
- `pip install yt-dlp`, and optionally `pip install "pillow>=9"` (it powers the thumbnail check)
- Optional: [ffmpeg](https://ffmpeg.org/download.html) for the `--visual` frame check

Paste this repo's link into Claude Code and say **"install this skill"**. Or copy it yourself:

```bash
git clone https://github.com/adnanpasha154-wq/ypp-check
# macOS / Linux
cp -r ypp-check/skills/ypp-check ~/.claude/skills/
# Windows (PowerShell)
Copy-Item -Recurse ypp-check\skills\ypp-check $HOME\.claude\skills\
```

## Use
In Claude Code:

```
check my channel for monetization risk: https://www.youtube.com/@yourchannel
```

The run takes a few minutes and uses only public data; it never logs in to your account. Claude will also ask four things public data can't show: who has access to your channel, licences for footage and voice, the AI disclosure setting, and whether you keep project files as proof.

You can also run the collector on its own:

```bash
python skills/ypp-check/scripts/collect.py "https://www.youtube.com/@yourchannel" --out ypp_report --visual
# several channels, or the same channel before/after:
python skills/ypp-check/scripts/compare.py ypp_report_old ypp_report --out compare.md
```

Privacy: The scripts run on your computer, read only public YouTube data, and never log in. Nothing is sent to us. Claude, which you are already using, reads the results to write the report.

## Credits
The 0–100 scoring rubric and the report idea are adapted from [TubeLab's audit-channel-risk](https://github.com/TubeLabHQ/youtube-research-skills) (MIT, © 2026 TubeLab). ypp-check needs no paid data: it uses only public channel data. It adds YouTube's 6 reviewer focus areas, the warning and appeal timelines, and the checklist of things public data can't see. It does not score termination risk, which needs data on terminated channels.

## Sources
- YouTube channel monetization policies: https://support.google.com/youtube/answer/1311392
- Disclosing AI content: https://support.google.com/youtube/answer/14328491
- YouTube Partner Program: https://support.google.com/youtube/answer/72851

Policies change. The skill quotes the wording it was built on (December 2026) and tells Claude to check the live pages.

## License
MIT. Made by [@itsadnanai](https://www.instagram.com/itsadnanai/).
