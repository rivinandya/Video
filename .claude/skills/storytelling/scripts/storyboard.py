#!/usr/bin/env python3
"""Render a multi-shot story: each shot via cinematic-video, crossfaded, with timed captions.

  python3 storyboard.py story.json out.mp4 [--draft] [--no-burn] [--keep]

Writes out.mp4, out.srt (captions) and out.narration.txt (voiceover script with timecodes).
See ../SKILL.md for the storyboard JSON format.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
CINEMATIC = os.path.normpath(os.path.join(HERE, "..", "..", "cinematic-video", "scripts", "cinematic.py"))
MAX_LINE = 42
MAX_WPS = 2.6  # warn above this spoken words per second


def tc(sec, sep=","):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def ass_tc(sec):
    cs = int(round(sec * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def wrap(text):
    lines = textwrap.wrap(text, MAX_LINE) or [""]
    if len(lines) > 2:
        print(f"warning: caption longer than 2 lines: {text!r}", file=sys.stderr)
    return lines


def ass_escape(s):
    return s.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def render_shot(i, shot, base, size, fps, tmp, draft):
    if shot.get("clip"):
        src = os.path.join(base, shot["clip"])
        out = os.path.join(tmp, f"shot{i}.mp4")
        w, h = size
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-t", str(shot["duration"]),
                        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps}",
                        "-an", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", out], check=True)
        return out
    img = os.path.join(base, shot["image"])
    cmd = [sys.executable, CINEMATIC, img, os.path.join(tmp, f"shot{i}.mp4"),
           "--move", shot.get("move", "dolly-in"), "--duration", str(shot["duration"]),
           "--fps", str(fps), "--size", f"{size[0]}x{size[1]}"]
    if draft:
        cmd += ["--crf", "23"]
    if "amount" in shot:
        cmd += ["--amount", str(shot["amount"])]
    scene = {}
    if shot.get("scene"):
        scene = json.load(open(os.path.join(base, shot["scene"])))
    if "focus" in shot:
        scene["focus"] = shot["focus"]
    if scene:
        p = os.path.join(tmp, f"scene{i}.json")
        json.dump(scene, open(p, "w"))
        cmd += ["--config", p]
    print(f"[shot {i + 1}] {shot.get('move', 'dolly-in')} {shot['duration']}s", flush=True)
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    return cmd[3]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("storyboard")
    ap.add_argument("out")
    ap.add_argument("--draft", action="store_true", help="960x540 fast preview")
    ap.add_argument("--no-burn", action="store_true", help="don't burn captions into the video")
    ap.add_argument("--keep", action="store_true", help="keep the per-shot temp files")
    a = ap.parse_args()

    sb = json.load(open(a.storyboard))
    base = os.path.dirname(os.path.abspath(a.storyboard))
    size = tuple(int(v) for v in sb.get("size", "1920x1080").split("x"))
    if a.draft:
        size = (960, round(960 * size[1] / size[0] / 2) * 2)
    fps = int(sb.get("fps", 30))
    cf = float(sb.get("crossfade", 0.8))
    shots = sb["shots"]
    for s in shots:
        s["duration"] = float(s.get("duration", 5))
        if s["duration"] <= 2 * cf:
            sys.exit(f"shot duration {s['duration']}s must be > 2x crossfade ({cf}s)")

    # global start time of each shot (shots overlap by the crossfade)
    starts, t = [], 0.0
    for s in shots:
        starts.append(t)
        t += s["duration"] - cf
    total = t + cf

    # captions in global time
    cues = []
    for s, st in zip(shots, starts):
        lines = s.get("lines", [])
        if not lines:
            continue
        slot = (s["duration"] - 1.0) / len(lines)
        for k, ln in enumerate(lines):
            at = float(ln.get("at", 0.5 + k * slot))
            dur = float(ln.get("dur", slot))
            words = len(ln["text"].split())
            if dur < 1.5 or words / dur > MAX_WPS:
                print(f"warning: {words} words in {dur:.1f}s is too fast: {ln['text']!r}", file=sys.stderr)
            cues.append((st + at, st + at + dur, ln["text"], ln.get("text2")))

    root = os.path.splitext(a.out)[0]
    with open(root + ".srt", "w") as f:
        for n, (b, e, t1, t2) in enumerate(cues, 1):
            body = "\n".join(wrap(t1) + ([t2] if t2 else []))
            f.write(f"{n}\n{tc(b)} --> {tc(e)}\n{body}\n\n")
    with open(root + ".narration.txt", "w") as f:
        if sb.get("title"):
            f.write(f"TITLE: {sb['title']}\n\n")
        for i, (s, st) in enumerate(zip(shots, starts)):
            f.write(f"Shot {i + 1} [{tc(st, '.')[3:-1]}]  {s.get('move', 'dolly-in')}, {s['duration']:g}s\n")
            for b, e, t1, t2 in cues:
                if st <= b < st + s["duration"] - cf + 0.01 or (i == len(shots) - 1 and b >= st):
                    f.write(f"  {tc(b, '.')[3:-1]}  {t1}\n" + (f"             {t2}\n" if t2 else ""))
            f.write("\n")

    tmp = tempfile.mkdtemp(prefix="story_")
    clips = [render_shot(i, s, base, size, fps, tmp, a.draft) for i, s in enumerate(shots)]

    # crossfade chain
    inputs, chain, prev, off = [], [], "[0:v]", 0.0
    for c in clips:
        inputs += ["-i", c]
    for i in range(1, len(clips)):
        off += shots[i - 1]["duration"] - cf
        lab = f"[x{i}]"
        chain.append(f"{prev}[{i}:v]xfade=transition=fade:duration={cf}:offset={off:.3f}{lab}")
        prev = lab
    if not chain:
        chain.append("[0:v]null[x0]")
        prev = "[x0]"

    if not a.no_burn and (cues or sb.get("title")):
        st = sb.get("caption_style", {})
        W, H = size
        fs = int(st.get("size", 46) * H / 1080)
        align = {"bottom": 2, "top": 8, "center": 5}[st.get("position", "bottom")]
        font = st.get("font", "Inter")
        ass = os.path.join(tmp, "captions.ass")
        with open(ass, "w") as f:
            f.write(f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n"
                    "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, "
                    "Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
                    f"Style: Cap,{font},{fs},&H00FFFFFF,&H00000000,&H80000000,0,0,1,{max(1, fs // 16)},"
                    f"{max(1, fs // 20)},{align},{W // 12},{W // 12},{int(H * 0.07)}\n"
                    f"Style: Title,{font},{int(fs * 1.9)},&H00FFFFFF,&H00000000,&H80000000,1,0,1,"
                    f"{max(1, fs // 12)},{max(1, fs // 14)},5,{W // 10},{W // 10},0\n\n"
                    "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
            if sb.get("title"):
                f.write(f"Dialogue: 0,{ass_tc(0.3)},{ass_tc(min(3.5, shots[0]['duration'] - 0.5))},Title,,0,0,0,,"
                        f"{{\\fad(500,600)}}{ass_escape(sb['title'])}\n")
            for b, e, t1, t2 in cues:
                body = "\\N".join(ass_escape(x) for x in wrap(t1))
                if t2:
                    body += f"\\N{{\\fs{int(fs * 0.78)}\\alpha&H30&}}{ass_escape(t2)}"
                f.write(f"Dialogue: 0,{ass_tc(b)},{ass_tc(e)},Cap,,0,0,0,,{{\\fad(250,300)}}{body}\n")
        chain.append(f"{prev}subtitles={ass}[vout]")
        prev = "[vout]"

    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chain),
                    "-map", prev, "-c:v", "libx264", "-crf", "23" if a.draft else "16",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], check=True)
    if not a.keep:
        subprocess.run(["rm", "-rf", tmp])
    print(f"wrote {a.out} ({total:.1f}s), {root}.srt, {root}.narration.txt")


if __name__ == "__main__":
    main()
