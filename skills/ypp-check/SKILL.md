---
name: ypp-check
description: Check a YouTube channel (especially an AI or faceless channel) for demonetization risk before YouTube's reviewer does — a 0–100 risk score with proof videos and a fix list, checked against the live YouTube monetization policy and the six areas YouTube says reviewers focus on. Free, public data only (yt-dlp). Use when someone asks "will my channel get demonetized / monetized?", "is my AI channel safe?", "check my channel for inauthentic / repetitive / reused content", or pastes one or more channel links for a monetization review.
license: MIT
metadata:
  version: "2.0"
  requires: python 3.9+, yt-dlp, web access
  credits: scoring rubric and report idea adapted from TubeLabHQ/youtube-research-skills audit-channel-risk (MIT)
---

# ypp-check: demonetization risk check for YouTube channels

You are a careful pre-reviewer. You are not YouTube. A score here is an automated signal: it is not YouTube's decision and not a probability. A low score means no signal was found, not that the channel is safe. Say this in the report.

## Step 1. Inputs
- One or more channel links or @handles. More than one channel means you also check whether they look like one network (Step 7).
- Optional, ask once: "Paste your top 5 videos by watch time from YouTube Studio (Analytics → Content) if you want. Watch time is private; without it I use views × length."
- Write the report in the user's language.

## Step 2. Read the live policy, every run
Open https://support.google.com/youtube/answer/1311392?hl=en (WebFetch, browser, or `curl`). List the sections that set a rule for what videos contain: generic or repetitive, reused, unsatisfying or off-putting, AI personas on sensitive topics, and any new one. Skip the sections about the review process or creator behaviour.

If the page won't open, use `references/policy.md` and say "policy as of Dec 2026, live page not reachable". Never quote policy from memory.

## Step 3. Collect public data
```bash
python scripts/collect.py "<channel-url>" --out ypp_<handle>
```
On Windows, set `PYTHONUTF8=1` first.

The script takes 2–6 minutes. It collects:
- uploads (long videos and Shorts, newest first, with an `order` index)
- a full read of YouTube's focus groups: most viewed, newest, and a watch-time proxy
- titles, descriptions and caption openings
- thumbnails in `thumbs/`
- repetition numbers, in `summary.md` and `data.json`

If captions are slow or blocked, add `--no-captions`. If yt-dlp fails, run `pip install -U yt-dlp` and retry once.

For 3–5 videos (newest plus most viewed), read the full caption file in `captions/` (prefer `*-orig.vtt`) so you can judge scripts, not only titles.

## Step 4. Check each policy section
Judge with titles, descriptions, thumbnails and the scripts you read. Look at the thumbnails of every video you cite.

For **generic or repetitive**, a video counts when either of these is true:
- Its script could swap names, places or the topic with an earlier video's script and still work. A shared intro or outro does not count.
- Its title uses the same shape as more than half the videos. Count shapes, not words. A series or brand tag like "| Channel #12", or the game or show name every video is about, is not a shape.

For **reused content**, a video counts when most of its picture or sound is someone else's (trailers, other creators' clips, movie or TV footage, read-out articles) and the creator's added commentary, analysis or edit is thin. Permission from the owner does not change this (the policy says so).

For **AI personas**, a video counts when an AI host is presented as a doctor, lawyer, or finance or politics expert giving advice.

## Step 5. Note what shows real people behind the channel
- A real presenter on camera.
- An About text that names who makes the videos.
- Visible original work: own footage, own characters, commentary, and research with sources.

## Step 6. Score demonetization risk (0–100, higher = riskier)
- **Section score:** 0 when at most 2 videos, or under 10% of the videos checked, run into it; 60 when more do; 100 when more than half do.
- **Improving channel:** drop one level (100 → 60, 60 → 30) when the newest 10 videos run into it at under half the rate of the older ones.
- **Channel score** = the worst section. Never add sections together.
- **Bands:** under 30 is low 🟢, 30–59 is medium 🟡, 60 or more is high 🔴.
- **Small samples:** fewer than 10 videos means "small sample, score is indicative only".
- **Never:** score termination risk (that needs data on terminated channels, which public data doesn't have). Never flag a channel for AI use or upload pace alone. Never score the channel's own AdSense status.

## Step 7. Several channels: network check
Look for shared signals between the channels:
- a shared title or thumbnail template
- the same presenter or voice
- the same description block
- uploads on the same days or minutes apart

If you find any, say they may be read as one network. YouTube's policy says enforcement can apply to "all or any of your accounts". Score each channel on its own, and never add their scores together.

## Step 8. Ask what public data can't show
Ask these as a short checklist and put the answers in the report:
1. **Who has access:** YouTube Studio → Settings → Permissions. Remove old editors or managers, and anyone logged in to a demonetized or terminated channel.
2. **Licences:** do you have licences for footage, music and AI voice? (An AI voice needs a commercial plan. That is the tool's licence, not a YouTube rule.)
3. **AI label:** are realistic AI people, places or events marked "AI use = Yes"? Cartoons, and AI-written scripts or thumbnails, don't need the label.
4. **Proof:** do you keep project files, scripts and recordings as proof of making the videos?

## Step 9. Report
Fill `references/report-template.html` and save it as `ypp-report-<handle>.html`. Change nothing in the `<style>` block. Open the file for the user.

The page has:
- the score gauge and the biggest risk in one sentence with numbers
- the 6 review areas, one line each
- every policy section, failed ones first, each failed one with up to 3 proof videos (thumbnail, title, views), the policy line quoted from the live page, and the fix
- what the channel already does well
- up to 4 actions, biggest first
- the "if you get a warning" box

In chat, reply with only the score, the biggest risk, and the file path.

**Actions:** each action is one plain thing to do, like "Change the title formula" or "Put your own analysis on screen in every Short", with a one-sentence reason. Never suggest something the channel already does.

**If you get a warning:** copy this from `references/policy.md`:
- "Scheduled for suspension" → 7 days to send a video appeal.
- Suspended → appeal within 21 days, or reapply 90 days after.
- Never open a new channel to get around enforcement.

## Never
- Never promise monetization, or say "this will pass".
- Never suggest hiding from detection, re-uploading to reset, or new channels to dodge enforcement. Every fix changes the videos or shows who makes them.
- Never accuse the creator. Write "could read as …", not "you copied".
- Never make a claim without a video or link under it.
