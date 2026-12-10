#!/usr/bin/env python3
"""Prepare and finish a private 16-second Google Vids short. No network calls."""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

WIDTH, HEIGHT, FPS = 1080, 1920, 24
SECONDS = 16
SOURCE_TOLERANCE = 0.24
LANGUAGE = "Hindi"
VOICE = "Dori"
VIDEO_SUFFIXES = {".mp4", ".mov"}
AUDIO_SUFFIXES = {".wav", ".mp3", ".m4a", ".aac", ".opus", ".ogg", ".flac", ".mp4"}
CAPTION_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Mobile,DejaVu Sans,53,&H00FAF8F0,&H00FFFFFF,&H0010180C,&H90090E0D,-1,0,0,0,100,100,0,0,1,3.8,2,2,108,108,287,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def run(*args, cwd=None):
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors="replace")
    if proc.returncode:
        raise ValueError(f"{args[0]} failed: {proc.stderr.strip()[-2300:]}")
    return proc


def field(data, key, limit=1200):
    result = data.get(key)
    if not isinstance(result, str) or not result.strip() or len(result) > limit:
        raise ValueError(f"{key}: supply text up to {limit} characters")
    return result.strip()


def number(val, label, max_value=SECONDS):
    if type(val) not in (float, int) or not math.isfinite(val) or not 0 <= val <= max_value:
        raise ValueError(f"{label}: expected seconds from 0 to {max_value}")
    return float(val)


def load_brief(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("brief must be a JSON object")
    for key in ("title", "style", "character_lock", "setting", "opening", "continuation", "hindi_narration"):
        data[key] = field(data, key)
    if not re.search(r"[\u0900-\u097f]", data["hindi_narration"]):
        raise ValueError("hindi_narration: supply Hindi in Devanagari")
    captions = data.get("captions")
    if not isinstance(captions, list) or not 1 <= len(captions) <= 16:
        raise ValueError("captions: supply 1 to 16 timed English cues")
    last_end = 0
    for cue in captions:
        if not isinstance(cue, dict):
            raise ValueError("each caption must be an object")
        start = number(cue.get("start"), "caption start")
        end = number(cue.get("end"), "caption end")
        caption = field(cue, "text", 70)
        lines = caption.splitlines()
        if start < last_end or end - start < 0.4:
            raise ValueError("caption cues must be ordered, not overlap and last at least 0.4s")
        if len(lines) > 2 or max(map(len, lines)) > 36 or re.search(r"[{}\\<>\x00-\x08\x0b-\x1f\u0900-\u097f]", caption):
            raise ValueError("use plain English captions, at most two lines of 36 characters")
        cue.update(start=start, end=end, text="\n".join(lines))
        last_end = end
    edits = data.get("narration_edits", [])
    if not isinstance(edits, list) or len(edits) > 16 or any(not isinstance(obj, dict) for obj in edits):
        raise ValueError("narration_edits: use an optional list of up to 16 segment objects")
    data["narration_edits"] = edits
    return data


def plan(data):
    common = (
        f"{data['style']} Keep the character design identical: {data['character_lock']} "
        f"Setting and lighting: {data['setting']} Natural articulated subject motion, not static "
        "image panning or zooming. Preserve required provenance marks. No dialogue, no narration, "
        "no titles or captions. Use scene-appropriate ambience and sound effects."
    )
    return {
        "title": data["title"],
        "renderer": "Signed-in Google Vids editor; requires included generation allowance",
        "settings": {"model": "Omni", "width": WIDTH, "height": HEIGHT, "fps": FPS, "aspect": "9:16"},
        "steps": [
            {"mode": "Create", "seconds": 8, "prompt": f"Create an eight-second 9:16 shot. {data['opening']} {common}"},
            {"mode": "Extend the first clip", "seconds": 8, "prompt": (
                "Continue directly from the last frame of the first shot. "
                f"{data['continuation']} {common}"
            )},
        ],
        "expected_total_seconds": SECONDS,
        "hindi_voiceover": {"language": LANGUAGE, "voice": VOICE, "script": data["hindi_narration"]},
        "english_captions": data["captions"],
        "finish": "Use the completed 16s clip (not both cards) and separate narration with the finish command.",
        "billable_api_enabled": False,
        "publish_enabled": False,
    }


def local_file(path, extensions):
    if not path.is_file() or path.suffix.lower() not in extensions:
        raise ValueError(f"expected a local {', '.join(sorted(extensions))} file: {path}")
    return path.resolve()


def probe(path):
    return json.loads(run(
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-show_streams", "-show_format", "-of", "json", str(path)
    ).stdout)


def streams(info, kind):
    return [item for item in info["streams"] if item.get("codec_type") == kind
            and not item.get("disposition", {}).get("attached_pic")]


def duration(info, stream):
    return float(stream.get("duration", info.get("format", {}).get("duration", 0)))


def check_picture(info):
    video = streams(info, "video")
    if len(video) != 1:
        raise ValueError("input needs one video stream")
    src = video[0]
    rotation = sum(abs(int(side.get("rotation", 0))) for side in src.get("side_data_list", []))
    if (src["width"], src["height"]) != (WIDTH, HEIGHT) or rotation or src.get("sample_aspect_ratio") not in (None, "N/A", "1:1"):
        raise ValueError("input must have native square-pixel 1080×1920 portrait frames; no auto-crop or upscale")
    rate = Fraction(src.get("avg_frame_rate", "0/1"))
    if abs(rate - FPS) > Fraction(1, 20):
        raise ValueError("input must be 24fps")
    if not abs(duration(info, src) - SECONDS) <= SOURCE_TOLERANCE:
        raise ValueError("input must be the complete 16-second extension")
    return src


def check_motion(path):
    log = run(
        "ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-protocol_whitelist", "file",
        "-i", str(path), "-map", "0:v:0", "-an", "-vf",
        "scale=270:480,freezedetect=n=-45dB:d=0.85", "-f", "null", "-"
    ).stderr
    freezes = [float(x) for x in re.findall(r"freeze_start:\s*([\d.]+)", log)]
    if any(x < 1.15 for x in freezes):
        raise ValueError("opening has a detected frame hold of at least 0.85s; fix the hook")
    return freezes


def ass_time(val):
    total = round(val * 100)
    s, hundredths = divmod(total, 100)
    minutes, seconds = divmod(s, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{seconds:02}.{hundredths:02}"


def ass_captions(captions):
    lines = [
        f"Dialogue: 0,{ass_time(cue['start'])},{ass_time(cue['end'])},Mobile,,0,0,0,,"
        + cue["text"].replace("\n", r"\N") for cue in captions
    ]
    return CAPTION_HEADER + "\n".join(lines) + "\n"


def narration_filters(edits, end):
    if not edits:
        if not 0.5 <= end <= SECONDS + 0.02:
            raise ValueError("narration duration must fit the short; trim or use narration_edits")
        return "[1:a:0]anull[spoken]"
    last_src = last_dst = 0
    for i, cue in enumerate(edits):
        start = number(cue.get("start"), "narration source start", end)
        stop = number(cue.get("end", end), "narration source end", end)
        at = number(cue.get("at"), "narration output start")
        if start + 0.001 < last_src or at + 0.001 < last_dst or stop - start < 0.10 or at + stop - start > SECONDS + 0.02:
            raise ValueError("narration segments must be ordered, never overlap and fit both tracks")
        last_src, last_dst = stop, at + stop - start
        edits[i] = {"start": start, "end": stop, "at": at}
    split = "[1:a:0]anull[r0]" if len(edits) == 1 else (
        f"[1:a:0]asplit={len(edits)}" + "".join(f"[r{i}]" for i in range(len(edits)))
    )
    segments = [
        f"[r{i}]atrim=start={s['start']:.4f}:end={s['end']:.4f},asetpts=PTS-STARTPTS,"
        f"adelay={round(s['at'] * 1000)}:all=1[n{i}]"
        for i, s in enumerate(edits)
    ]
    mix = "[n0]anull[spoken]" if len(edits) == 1 else (
        "".join(f"[n{i}]" for i in range(len(edits))) + f"amix=inputs={len(edits)}:normalize=0[spoken]"
    )
    return ";".join([split, *segments, mix])


def finish(args, data):
    picture = local_file(args.picture, VIDEO_SUFFIXES)
    voice = local_file(args.voice, AUDIO_SUFFIXES)
    if picture == voice:
        raise ValueError("source visuals and separate Hindi narration must be different files")
    output = args.output.resolve()
    report = output.with_suffix(".qc.json")
    if output.suffix.lower() != ".mp4" or output.exists() or report.exists():
        raise ValueError("choose a new .mp4 output path (the CLI never overwrites files)")
    bg = probe(picture)
    check_picture(bg)
    freezes = check_motion(picture)
    narration = probe(voice)
    voice_tracks = streams(narration, "audio")
    if len(voice_tracks) != 1:
        raise ValueError("narration needs exactly one audio stream")
    voice_duration = duration(narration, voice_tracks[0])
    timing = narration_filters(data["narration_edits"], voice_duration)
    voice_mix = (
        "[spoken]highpass=f=92,acompressor=threshold=0.115:ratio=2.1:attack=7:release=100:"
        "makeup=1.5,volume=1.49,aformat=channel_layouts=stereo,apad=whole_dur=16,atrim=end=16"
    )
    if streams(bg, "audio"):
        filters = (
            f"{timing};{voice_mix}[n];[0:a:0]acompressor=threshold=0.075:ratio=4.5:"
            "attack=6:release=135:makeup=1.35,volume=1.30[fx];"
            "[n][fx]amix=inputs=2:duration=first:normalize=0,"
            "alimiter=limit=0.86:level=false:latency=true[out]"
        )
    else:
        filters = f"{timing};{voice_mix},alimiter=limit=0.86:level=false:latency=true[out]"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".vids-finish-") as work:
        temp = Path(work)
        (temp / "english.ass").write_text(ass_captions(data["captions"]), encoding="utf-8")
        run(
            "ffmpeg", "-hide_banner", "-v", "error", "-nostdin",
            "-protocol_whitelist", "file", "-i", str(picture),
            "-protocol_whitelist", "file", "-i", str(voice),
            "-filter_complex", filters, "-map", "0:v:0", "-map", "[out]",
            "-map_metadata", "-1", "-map_chapters", "-1", "-vf", "ass=english.ass,fps=24",
            "-c:v", "libx264", "-preset", args.preset, "-crf", "19", "-maxrate", "7000k",
            "-bufsize", "14000k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", "-t", str(SECONDS), "finished.mp4", cwd=temp
        )
        final = temp / "finished.mp4"
        checked = probe(final)
        check_picture(checked)
        if not streams(checked, "audio"):
            raise ValueError("output audio is missing")
        run("ffmpeg", "-hide_banner", "-v", "error", "-xerror", "-i", str(final), "-f", "null", "-")
        (temp / "qc.json").write_text(json.dumps({
            "duration_seconds": duration(checked, streams(checked, "video")[0]),
            "width": WIDTH, "height": HEIGHT, "fps": FPS,
            "caption_cues": len(data["captions"]), "source_freeze_starts_seconds": freezes,
            "decoded": True, "publication": "none",
            "manual_review": "Check hook, character continuity, true animation and audio/caption sync.",
        }, indent=2) + "\n", encoding="utf-8")
        # Exclusive hard links avoid overwriting a result even if two runs finish together.
        output.hardlink_to(final)
        try:
            report.hardlink_to(temp / "qc.json")
        except OSError:
            output.unlink()
            raise
    print(output)
    print(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    prepare = modes.add_parser("plan", help="print Google Vids settings and prompts as JSON")
    prepare.add_argument("--brief", type=Path, required=True)
    edit = modes.add_parser("finish", help="finish already-generated local media; never upload it")
    edit.add_argument("--brief", type=Path, required=True)
    edit.add_argument("--picture", type=Path, required=True)
    edit.add_argument("--voice", type=Path, required=True)
    edit.add_argument("--output", type=Path, required=True)
    edit.add_argument("--preset", default="fast", choices=("fast", "veryfast", "ultrafast"))
    args = parser.parse_args()
    try:
        data = load_brief(args.brief)
        if args.mode == "plan":
            print(json.dumps(plan(data), ensure_ascii=False, indent=2))
        else:
            finish(args, data)
    except (OSError, ValueError, KeyError, ZeroDivisionError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
