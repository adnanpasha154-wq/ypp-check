# ypp-check

**Check your YouTube channel for monetization risk before YouTube's reviewer does.** A free Claude Code skill, built for AI and faceless channels.

AI channels are losing monetization, and YouTube's reason is almost never "you used AI". It is usually one of these:
- **template content:** every video has the same hook, voice and structure, and only the topic changes
- **reused content:** clips or footage with no real commentary
- **an AI host giving health, finance, legal or political advice**

This skill reads your channel's public data the way YouTube says its reviewers look at a channel. It then shows you where you could get flagged, with evidence and fixes.

> Not affiliated with YouTube. No guarantee of monetization. It flags risks early; it does not decide anything.

## What it checks
YouTube says reviewers may focus on six areas. The skill samples all six:
1. Main theme
2. Most viewed videos
3. Newest videos
4. Biggest share of watch time (a proxy from public views × length, or paste your Studio numbers)
5. Titles, thumbnails and descriptions
6. The About section

It measures:
- repeated title patterns
- near-identical descriptions
- the same opening words in every video (from the captions)
- same-length videos
- sensitive-topic words

Claude then looks at your thumbnails, reads the evidence against YouTube's published policy text, and writes a report:
- ✅ looks fine, ⚠️ watch, or ❌ high risk for each area
- the titles and links behind every flag
- a fix list in order

## Install
Requirements:
- [Claude Code](https://claude.com/claude-code) (needs a paid Claude plan, Pro or higher, or an API key; the skill itself is free and open source)
- Python 3.9+
- `pip install yt-dlp`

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
python skills/ypp-check/scripts/collect.py "https://www.youtube.com/@yourchannel" --out ypp_report
```

## Sources
- YouTube channel monetization policies: https://support.google.com/youtube/answer/1311392
- Disclosing AI content: https://support.google.com/youtube/answer/14328491
- YouTube Partner Program: https://support.google.com/youtube/answer/72851

Policies change. The skill quotes the wording it was built on (December 2026) and tells Claude to check the live pages.

## License
MIT. Made by [@itsadnanai](https://www.instagram.com/itsadnanai/).
