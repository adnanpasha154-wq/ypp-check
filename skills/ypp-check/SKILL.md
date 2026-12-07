---
name: ypp-check
description: Check a YouTube channel (especially an AI or faceless channel) for demonetization risk before YouTube's reviewer does — a 0–100 risk score with proof videos and a fix list, checked against the live YouTube monetization policy and the six areas YouTube says reviewers focus on. Free, public data only (yt-dlp). Use when someone asks "will my channel get demonetized / monetized?", "is my AI channel safe?", "check my channel for inauthentic / repetitive / reused content", or pastes one or more channel links for a monetization review.
license: MIT
metadata:
  version: "2.1"
  requires: python 3.9+, yt-dlp, web access; optional Pillow (thumbnail sameness) and ffmpeg (--visual)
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

Also open the change log https://support.google.com/youtube/answer/10008196?hl=en and note any entry newer than the date in `references/policy.md`.

If the page won't open, use `references/policy.md` and say "policy as of Dec 2026, live page not reachable". Never quote policy from memory.

## Step 3. Collect public data
```bash
python scripts/collect.py "<channel-url>" --out ypp_<handle>_<yyyymmdd> --visual
```
If ffmpeg is missing, the script says so and skips `--visual` on its own. If Pillow is missing, `pip install "pillow>=9"` once; without it the thumbnail check is skipped.

The script takes 3–8 minutes. It collects:
- uploads (long videos and Shorts, newest first, with an `order` index)
- a full read of YouTube's focus groups: most viewed, newest, and a watch-time proxy
- titles, descriptions and caption openings
- thumbnails in `thumbs/`, and a picture-sameness hash of every upload's thumbnail
- with `--visual`: one contact sheet per sampled video in `frames/` (12 frames from its first 60 s) and `still_share`, the share of seconds where the picture barely changes
- repetition numbers, in `summary.md` and `data.json`: titles, descriptions, openings, thumbnails, each with newest 10 vs older; warning words (credits/permission lines, compilation or recap words, dubbed, shock or distress, kids words); most hashtags in one description; links and emails (emails are only for `compare.py`: never put an email address in the report)

If captions are slow or blocked, add `--no-captions`. If yt-dlp fails, run `pip install -U yt-dlp` and retry once.

For 3–5 videos (newest plus most viewed), read the full caption file in `captions/` (prefer `*-orig.vtt`) so you can judge scripts, not only titles.

Look at every contact sheet in `frames/`. They show what the reviewer sees, which titles can't: whose footage it is (trailers, TV, film, other creators' watermarks, TikTok/Instagram logos), whether it is still images with a voice (image slideshow), stock clips only, or a real presenter. A `still_share` above 0.6 suggests mostly still pictures. That cut-off is rough (from 3 test videos), and slow zoom or pan slideshows read as moving, so a low number does not clear a video. Confirm on the sheet before you call it a slideshow (a calm talking head is also still).

## Step 4. Check each policy section
Judge with titles, descriptions, thumbnails and the scripts you read. Look at the thumbnails of every video you cite.

For **generic or repetitive**, a video counts when either of these is true:
- Its script could swap names, places or the topic with an earlier video's script and still work. A shared intro or outro does not count.
- Its title uses the same shape as more than half the videos. Count shapes, not words. A series or brand tag like "| Channel #12", or the game or show name every video is about, is not a shape.

For **reused content**, a video counts when most of its picture or sound is someone else's (trailers, other creators' clips, movie or TV footage, read-out articles) and the creator's added commentary, analysis or edit is thin. Permission from the owner does not change this (the policy says so).

For **AI personas**, a video counts when an AI host is presented as a doctor, lawyer, or finance or politics expert giving advice.

How to use the numbers (they point you at videos; they never count on their own):
- **Thumbnails with a near-twin:** counts toward generic or repetitive only when the picture itself repeats and only the words change. One brand layout with a different picture each time is normal. A presenter in the same room, or auto-picked frames from the same set, also match; that is not a risk. Open the `examples` ids before you say anything.
- **Warning words:** "credits/permission" and "compilation or recap" send you to the reused content check; "dubbed" too (a translated copy of someone else's video is still reused). Music credits and CC-BY lines are normal and required; they are not a reuse sign. "Shock or distress" sends you to unsatisfying or off-putting: look for the same disturbing theme repeated without a story, animals in danger, or fake deaths and disasters. "Kids words" send you to the made-for-kids question in Step 8. Game names and generic words make false hits; check the video.
- **Hashtags:** mention only if a description has more than 60 (YouTube then ignores all of them), as metadata cleanup, not as a monetization section.
- **Newest 10 vs older:** use it for the improving-channel rule in Step 6.
- **Upload activity (from 1 Feb 2027):** only matters if the channel is already in YPP. If neither "2 long videos" nor "5 Shorts in last 90 days" is true, add one line: the channel may count as inactive unless its watch hours or Shorts views meet the other route (see `references/policy.md` §8). "unknown" means the date could not be read; say nothing.
- **Shorts built on other people's clips:** besides the reused content section, say that YouTube said in Oct 2026 it is reducing the reach of such Shorts channels (`references/policy.md` §9).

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
Experimental. Open every match before you mention it. Use only on the user's own channels; never as evidence that someone else's channels are linked.

Run each channel through Step 3, then:
```bash
python scripts/compare.py ypp_<a>_<date> ypp_<b>_<date> [more] --out compare.md
```
It reports near-identical thumbnails (3+ pairs, same format), shared description lines (credit and subscribe lines ignored), shared specific links or emails, the same title template, 3+ uploads within 10 minutes, and alike About sections. Also look yourself for the same presenter or voice. Two or more shared signals are worth a look: they may be read as one network. YouTube's policy says enforcement can apply to "all or any of your accounts". Score each channel on its own, and never add their scores together.

## Step 7b. Re-check (progress over time)
If the user ran ypp-check before, find the old `ypp_<handle>_<date>` folder (ask for it) and run `compare.py old new`. Put the before/after table in the report under "Since your last check". Changing only titles or thumbnails moves these numbers but not what a reviewer sees. The videos have to change. A reviewer looks at the newest videos first, so a falling trend in the newest 10 is the progress to show.

## Step 8. Ask what public data can't show
Ask these in one message, six short questions, and say any can be answered "skip". Ask Q6 only when kids words hit or the contact sheets look aimed at children. Put the answers in the report:
1. **Who has access, and linked channels:** YouTube Studio → Settings → Permissions. Remove old editors or managers, and anyone logged in to a demonetized or terminated channel. Do other channels share this AdSense account? Public data can't see this link (creator reports, unverified, often blame it when a second channel goes down with the first).
2. **Licences:** do you have licences for footage, music and AI voice? (An AI voice needs a commercial plan. That is the tool's licence, not a YouTube rule.)
3. **AI label:** are realistic AI people, places or events marked "AI use = Yes"? Cartoons, and AI-written scripts or thumbnails, don't need the label.
4. **Proof:** do you keep project files, scripts and recordings as proof of making the videos?
5. **Strikes and claims:** YouTube Studio → Channel → Status and features (or Settings → Channel → Feature eligibility). Any Community Guidelines or copyright strike? Many Content ID claims on the same kind of footage are also a reused-content warning sign, even when the claim itself only shares revenue.
6. **Made for kids:** which audience setting is used? Made-for-kids videos lose personalised ads and comments, and YouTube's kids quality principles can limit monetization of low-quality kids content (check the live page before quoting it).

## Step 9. Report
Fill `references/report-template.html` and save it as `ypp-report-<handle>.html`. Change nothing in the `<style>` block. Open the file for the user.

Write the whole page in the user's language: Hindi, Hinglish (Roman Hindi) or English, whichever they wrote in. Keep policy quotes in English (that is the wording YouTube enforces) and add a one-line translation under each. Plain words: a 14-year-old creator on a phone should understand every sentence.

The page has:
- the score gauge and the biggest risk in one sentence with numbers
- the 6 review areas, one line each
- every policy section, failed ones first, each failed one with up to 3 proof videos (thumbnail, title, views), the policy line quoted from the live page, and the fix
- what the channel already does well
- up to 4 actions, biggest first
- the "if you get a warning" box
- "Since your last check" (only after a re-check)
- "How this was checked": the counts collected, what was looked at by eye, and this privacy line as written: "The scripts run on your computer, read only public YouTube data, and never log in. Nothing is sent to us. Claude, which you are already using, reads the results to write the report."

Never put an email address in the report, even one found in the channel's own descriptions.

In chat, reply with only the score, the biggest risk, and the file path.

**Actions:** each action is one plain thing to do, like "Change the title formula" or "Put your own analysis on screen in every Short", with a one-sentence reason. Never suggest something the channel already does.

**If you get a warning:** copy this from `references/policy.md`:
- "Scheduled for suspension" → 7 days to send a video appeal.
- Suspended → appeal within 21 days, or reapply 90 days after.
- Never open a new channel to get around enforcement.
- Appeal video (creator reports, unverified, not a YouTube rule: say so): creators who won showed how they make the videos (script, project files, recording, edit timeline) in a few minutes.

## Never
- Never promise monetization, or say "this will pass".
- Never suggest hiding from detection, re-uploading to reset, or new channels to dodge enforcement. Every fix changes the videos or shows who makes them.
- Never accuse the creator. Write "could read as …", not "you copied".
- Never make a claim without a video or link under it.
