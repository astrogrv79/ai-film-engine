import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import google_vids_short as vids

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "presets" / "example.google-vids.json"
TOOLS = shutil.which("ffmpeg") and shutil.which("ffprobe")


def command(*args, check=True):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=check)


class Planning(unittest.TestCase):
    def test_default_recipe(self):
        result = command(sys.executable, "google_vids_short.py", "plan", "--brief", str(EXAMPLE))
        job = json.loads(result.stdout)
        self.assertEqual(job["settings"], {"model": "Omni", "width": 1080, "height": 1920, "fps": 24, "aspect": "9:16"})
        self.assertEqual([step["seconds"] for step in job["steps"]], [8, 8])
        self.assertIn("last frame", job["steps"][1]["prompt"])
        self.assertIn("notched left ear", job["steps"][0]["prompt"])
        self.assertIn("notched left ear", job["steps"][1]["prompt"])
        self.assertEqual(job["hindi_voiceover"]["voice"], "Dori")
        self.assertFalse(job["billable_api_enabled"])
        self.assertFalse(job["publish_enabled"])

    def test_bad_captions_are_rejected(self):
        data = vids.load_brief(EXAMPLE)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "brief.json"
            for overrides in ({"start": 0.8}, {"text": r"{\\alpha&HFF&}Hidden"}, {"text": "x" * 37}):
                with self.subTest(overrides=overrides):
                    altered = json.loads(json.dumps(data))
                    altered["captions"][1].update(overrides)
                    path.write_text(json.dumps(altered), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        vids.load_brief(path)

    def test_bad_narration_segments_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "never overlap"):
            vids.narration_filters([{"start": 0, "end": 2, "at": 1}, {"start": 2, "at": 2}], 3)


@unittest.skipUnless(TOOLS, "FFmpeg and FFprobe are required")
class LocalExport(unittest.TestCase):
    def test_cli_finish_checks_and_exports(self):
        with tempfile.TemporaryDirectory() as work:
            source, still, voice, out = [Path(work) / f for f in ("motion.mp4", "still.mp4", "voice.wav", "ready.mp4")]
            for source_pattern, path in (
                ("testsrc2=s=270x480:r=24:d=16", source),
                ("color=c=blue:s=270x480:r=24:d=16", still),
            ):
                command("ffmpeg", "-hide_banner", "-v", "error", "-f", "lavfi", "-i", source_pattern,
                        "-vf", "scale=1080:1920", "-c:v", "libx264", "-preset", "ultrafast",
                        "-threads", "4", str(path))
            command("ffmpeg", "-hide_banner", "-v", "error", "-f", "lavfi",
                    "-i", "sine=frequency=440:duration=11.07", str(voice))
            failed = command(sys.executable, "google_vids_short.py", "finish", "--brief", str(EXAMPLE),
                             "--picture", str(still), "--voice", str(voice), "--output", str(out), check=False)
            self.assertEqual(failed.returncode, 2)
            self.assertIn("opening has a detected frame hold", failed.stderr)
            self.assertFalse(out.exists())
            args = [sys.executable, "google_vids_short.py", "finish", "--brief", str(EXAMPLE),
                    "--picture", str(source), "--voice", str(voice), "--output", str(out), "--preset", "ultrafast"]
            command(*args)
            info = vids.probe(out)
            self.assertEqual((vids.streams(info, "video")[0]["width"], vids.streams(info, "video")[0]["height"]), (1080, 1920))
            self.assertEqual(vids.streams(info, "audio")[0]["codec_name"], "aac")
            self.assertTrue(json.loads(out.with_suffix(".qc.json").read_text())["decoded"])
            self.assertIn("never overwrites", command(*args, check=False).stderr)


if __name__ == "__main__":
    unittest.main()
