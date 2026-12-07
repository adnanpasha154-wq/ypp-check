---
name: ypp-check
description: Check a YouTube channel (especially an AI or faceless channel) against YouTube's channel monetization policies before a reviewer does — template/repetitive content, reused content, off-putting content, AI personas on sensitive topics, AI disclosure — using the six areas YouTube says reviewers focus on. Use when someone asks "will my channel get monetized / demonetized?", "is my AI channel safe?", "check my channel for inauthentic content", or pastes a channel link for a monetization review.
---

# ypp-check — monetization risk check for a YouTube channel

You act as a careful pre-reviewer. You are not YouTube, you do not know YouTube's internal thresholds, and nothing you say guarantees monetization. Say that once at the start of the report and once at the end.

## Step 1. Get the channel
Ask for the channel link (`https://www.youtube.com/@handle` or `/channel/UC…`) if you don't have it. Optional, and ask once: "Do you want to paste your top 5 videos by watch time from YouTube Studio (Analytics → Content)? Watch time is private; without it I use views × length as a stand-in."

## Step 2. Collect public data
Needs Python 3.9+ and yt-dlp (`pip install yt-dlp`). Run from this skill's folder:

```bash
python scripts/collect.py "<channel-url>" --out ypp_report
```

The run takes 2–6 minutes. It lists uploads (long and Shorts) and opens a sample from YouTube's focus areas: most viewed, newest, and a watch-time proxy. It also reads titles, descriptions and the first words of the captions, saves thumbnails, and measures repetition.

Add `--no-captions` if caption downloads are slow or blocked. If yt-dlp fails, tell the user to update it (`pip install -U yt-dlp`) and retry once.

## Step 3. Read everything before judging
1. `references/policy.md`: the policy wording the check is based on. Quote from it, never from memory.
2. `ypp_report/summary.md` and `ypp_report/data.json`.
3. Look at the thumbnails in `ypp_report/thumbs/` (at least 6, mixed focus groups), and judge whether they look interchangeable. Read the sampled titles, descriptions and opening words side by side.

## Step 4. Judge each area
Give each area a status: ✅ looks fine · ⚠️ watch · ❌ high risk. Always back the status with evidence from this channel (titles, links, numbers). The numbers are heuristics, never YouTube thresholds.

| Area | What to look at | Signals that raise risk |
|---|---|---|
| Generic / repetitive | title shapes, opening words, descriptions, thumbnails, durations | Same title frame on most videos (`most_common_title_opening` repeated), near-twin share ≥ 0.3, same opening line, identical description body, same-length videos (low duration CV) with the same structure, only the topic word changes |
| Same situation, same outcome | the stories themselves | Characters placed in the same scenario with the same ending, video after video |
| Reused content | descriptions, titles, the visuals in thumbnails | Clips, trailers, movie or game footage, other creators' videos, or news text read out, with no visible commentary or substantive edit |
| Off-putting / shock | titles, thumbnails | Repeated disaster, death or animal-distress hooks; fake "breaking" claims; stitched unrelated AI clips |
| AI persona on sensitive topics | `sensitive_topic_words`, About, titles | An AI host presented as a doctor, lawyer or finance or political expert giving advice. This is the strictest rule (not allowed to monetize). |
| Mass-production feel | cadence, Shorts count, sameness | Many uploads per day in the same template |
| AI disclosure | what is shown | Realistic AI people or places, or real people saying things they didn't: needs "AI use" = Yes. Cartoons and AI-written scripts don't. |

Look for what the channel does well too (a distinct story per video, own characters, commentary, own voice, research) and name it. The policy allows templates when "the final product must still demonstrate your creative vision".

## Step 5. Ask what public data can't show
Ask these as a short checklist, then fold the answers into the report:
1. Who has access to the channel (YouTube Studio → Settings → Permissions)? Remove old editors or managers, and anyone connected to a demonetized or terminated channel.
2. Is any of the footage, music or voice not yours? What licence do you have? (An AI voice needs a commercial licence. That is the tool's licence, not a YouTube rule.)
3. Do any videos show realistic AI people, places or events? Is "AI use" set to Yes on those?
4. Do you keep project files, scripts and recordings that prove you made the videos?

## Step 6. Write the report
Use plain words and keep it short. Reply in the user's language.

```
# Monetization risk check: <channel> (<date>)
Not YouTube. No guarantee. Based on YouTube's public policy as of <date> and this channel's public data.

Overall: <✅ / ⚠️ / ❌> — <one sentence>

## The 6 review areas
1. Main theme: …
2. Most viewed videos: …
3. Newest videos: …
4. Watch time (proxy or Studio data): …
5. Titles, thumbnails, descriptions: …
6. About section: …

## Risks found (highest first)
- ❌/⚠️ <policy area> — evidence: <titles/links/numbers> — why it matters: <short policy quote> — fix: <concrete next step>

## What's already good
- …

## Fix list (do these in order)
1. …
```

Fixes must be specific to this channel: what to change in the next 5 videos, which titles or descriptions to rewrite, what to add (commentary, own story beat, own visuals). Never suggest deleting or reuploading to dodge a review, or opening a new channel to escape enforcement. Policy says that can affect all of the owner's accounts.

## Never
- Never promise monetization, or say "this will pass".
- Never invent YouTube thresholds or rules. Quote `references/policy.md` or the live page.
- Never accuse the creator. Say "this could read as…", not "you copied".
