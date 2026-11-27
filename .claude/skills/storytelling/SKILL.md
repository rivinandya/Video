---
name: storytelling
description: Turn photos or clips into a story: a short story or backstory for an image, timed voiceover narration, a multi-shot storyboard (each shot with a camera move that the cinematic-video skill renders), on-screen captions/subtitles, and social titles/hooks/captions. Use when the user asks for a story, narrative, script, voiceover, narration, storyboard, shot list, "make it tell a story", a short film or reel from one or more photos, subtitles/captions on a clip, or a caption/hook for a post. Works in English, Indonesian or both.
---

# Storytelling for photos and short videos

This skill writes the words and plans the shots. The **cinematic-video** skill makes the motion. `scripts/storyboard.py` puts it all together: it renders every shot, joins them with crossfades, and burns in timed captions.

## 1. Find out what kind of story is wanted

If the user didn't say, assume these defaults and state them in one line rather than asking:

| choice | default | options |
|---|---|---|
| output | storyboard + narration + rendered video | story only · narration only · captions only · social copy only |
| tone | calm, cinematic, observational | dramatic · warm/nostalgic · funny · kids' story · documentary · eco/awareness |
| language | the language the user writes in | `en`, `id`, or bilingual (two caption lines) |
| length | 15 s (3 shots × 5 s) | 6–10 s hook · 30 s · 60 s |
| format | 16:9, 1920x1080 | 9:16 for Reels/TikTok/Shorts (crop the source first) |

## 2. Look before you write

Study each image and write down, privately, what is actually there: the subject, setting, light, time of day, mood, and one **specific, surprising detail** (e.g. the red cord trailing into the stream). Stories are built on concrete details. Don't invent things that contradict the picture. If you add backstory that the picture can't show, it's fiction, so keep it consistent with what's visible.

## 3. Shape the story

Use a small arc, even for 10 seconds. See `references/story-craft.md` for arcs, tone guides, hooks and examples.

- **Hook (first 1–2 s):** a question, a contrast or a striking detail. Never open with "This is a photo of…".
- **Turn:** something changes or is revealed. Camera moves do this well: a `dolly-out` reveals context, and a `dolly-in` builds intimacy or tension.
- **Ending:** a resonant image or line, not a summary. If it's an awareness piece, end with a quiet call to action.

Match camera moves to the beat:

| beat | move | why |
|---|---|---|
| opening / establishing | `crane-down` or slow `dolly-in` | settles the viewer into the place |
| detail / intimacy / tension | `dolly-in` (0.15–0.25) | pulls attention to one thing |
| reveal / consequence / scale | `dolly-out` (0.25–0.35) | shows what the detail is part of |
| journey / time passing | `truck-left/right` (0.03) | lateral drift reads as movement through the scene |
| pause / reflection / ending | `static` cinemagraph | stillness lets the last line land |

With only one photo, tell the story through different moves and focus points on that same image: wide → detail → reveal.

## 4. Write narration that fits the time

- Spoken pace: about **2.3 words/s in English** and **2.0 words/s in Indonesian** for calm narration (faster for upbeat content). Leave about 0.5 s of silence at the start and end of each shot.
- One idea per shot, with short sentences. Write for the ear: concrete nouns, present tense, no lists.
- Captions: at most about 42 characters per line and two lines per caption, each on screen for at least 1.5 s. `storyboard.py` wraps text and warns if a caption is too long for its time.
- Bilingual: put the main language in `text` and the second in `text2`. They're shown as two lines, with the second one smaller.

## 5. Write the storyboard JSON

Copy `examples/forest-stream-story.json`. Keys:

| key | meaning |
|---|---|
| `title` | optional title card text, shown over the first shot |
| `size`, `fps`, `crossfade` | output size (`"1920x1080"`), fps (30), crossfade seconds between shots (0.8) |
| `caption_style` | `{"font":"Inter", "size":46, "position":"bottom"}` (`bottom`/`top`/`center`) |
| `shots[]` | each shot: `image`, `scene` (cinematic-video scene JSON; omit it for a simple move without masks), `move`, `amount`, `duration`, `focus` (overrides the scene's focus, which lets one image give several shots), or `clip` (use an existing mp4 instead of rendering) |
| `shots[].lines[]` | captions/narration: `{"text": "...", "text2": "...", "at": 0.6, "dur": 3.5}`. `at`/`dur` are seconds within the shot. Omit them to split the shot evenly. |

Paths are relative to the storyboard file.

## 6. Render

```bash
python3 .claude/skills/storytelling/scripts/storyboard.py story.json out.mp4 --draft   # 960x540, fast check
python3 .claude/skills/storytelling/scripts/storyboard.py story.json out.mp4           # final
```

It writes `out.mp4`, `out.srt` (captions for upload platforms), and `out.narration.txt` (the voiceover script with timecodes, for recording or text-to-speech). Use `--no-burn` to keep the video clean and deliver captions only as SRT.

Requirements are the same as cinematic-video (`numpy`, `opencv-python-headless`, `ffmpeg` with libass). Rendering is slow: the 15 s example took about 8 min as a `--draft` on 4 cores, and a 1080p final takes longer. Run it in the background, and get the wording and timing right from the `.srt` and `.narration.txt` (written before any rendering) before the final render.

Verify: make a contact sheet with one frame per shot (`ffmpeg -i out.mp4 -vf "fps=1/5,scale=640:-1,tile=1x3" -frames:v 1 sheet.jpg`), then look at it. Check that captions are readable, don't cover the subject, and that the crossfades don't land mid-sentence.

## 7. Deliver

Give the user:
1. The video, plus the SRT and narration files.
2. The story text or narration in chat, so they can tweak the wording.
3. If they asked for social posts: one hook line, a 1–2 sentence caption, and 3–6 relevant hashtags in the post's language.

There is no voice audio here (no TTS engine in this setup). Say so, and point them to the narration file to record themselves or paste into a TTS tool. Say which motion is synthetic, as the cinematic-video skill requires.
