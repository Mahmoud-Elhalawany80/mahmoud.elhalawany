---
name: video-analyzer
description: Analyze a video shot by shot from a URL (Facebook, Instagram, TikTok, YouTube, X) or a local file. Use when the user shares a video link or file and asks to watch it, summarize it, break it down, or take ideas from it ("شوف الفيديو", "حلل الفيديو", "watch this reel").
---

# Video Analyzer

Turn a video into something you can read: metadata, a frame-by-frame visual breakdown, and the speech when possible.

## Steps

1. **Get the video.** Use a new, empty folder in the scratchpad for each video.
   ```bash
   pip install -q yt-dlp   # only if missing
   bash .claude/skills/video-analyzer/scripts/grab.sh "<url-or-file>" <out_dir>
   ```
   The script downloads the video, saves `info.json`, and writes `sheet_N.jpg` contact sheets (one frame every 2 s, 5x2 grid) plus `audio.wav`.
   If the download fails because of a login wall, tell the user and ask for the file.

2. **Read the metadata.** Use the title, description, uploader and duration from `info.json` (`python3 -I -c 'import json;...'`).

3. **Look at every contact sheet** with the Read tool. Frames run left-to-right, top-to-bottom, 2 s apart. For short videos (< 20 s) use `INTERVAL=1`.

4. **Speech (optional).** If `whisper` or `faster-whisper` is installed, transcribe `audio.wav`. Otherwise say the transcript is unavailable. Don't guess what was said.

5. **Write the breakdown:**
   - One-line summary.
   - Timeline: `00:00–00:06 | what is on screen | on-screen text`.
   - Format notes: hook (first 2 s), pacing (cut every N s), style, captions, CTA.
   - **Actionable items:** what the user can do or build from this video. If it lists tools or skills, say which already exist in this session and which can be built.

Write in the user's language (Arabic if they wrote in Arabic).
