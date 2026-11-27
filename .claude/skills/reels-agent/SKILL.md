---
name: reels-agent
description: Short-form content agent for Instagram Reels, TikTok and YouTube Shorts. Finds what's trending in a niche, breaks down why top reels worked, and writes ready-to-shoot scripts. Use for "ابحث عن الترندات", "اكتبلي سكريبت ريل", "why did this reel go viral", "content ideas for my page".
---

# Reels Agent: Find → Understand → Convert

## 1. Find
- Ask for (or infer) the niche, language/dialect, target audience and 1–3 reference accounts.
- Search the web for current trends in that niche (formats, sounds, hooks, topics from the last 30 days). Use the extended search mode for recent trends. Cite sources.
- If the user gives reel links, analyze each with the `video-analyzer` skill.
- Output a table: `Format | Example | Views (if known) | Why it's spreading`. Mark outliers (e.g. "27x the account's average").

## 2. Understand — "Why it worked"
For each top reel, score these:
- **Hook**: what happens in the first 1 s (bold question, pattern break, result first).
- **Length** and **pacing** (cut every N s).
- **Structure**: hook → tension → payoff → CTA.
- **Visual**: captions, face on camera, b-roll, screen recording.
- **Emotion/value**: curiosity, utility, humor, status.
Then pull out 3–5 patterns the user can reuse.

## 3. Convert — scripts
Write 3 scripts per request, each with:
```
Title / angle:
Hook (0–2s): spoken line + on-screen text
Beats: [time] spoken | on-screen | shot/b-roll
CTA:
Caption + 5 hashtags:
Length target: 20–35s
```
Write in the user's dialect. Make the hook specific, not generic. Give one variant with a different hook for A/B testing.

You can't post or read private account analytics. Say so if asked, and ask the user to paste their numbers.
