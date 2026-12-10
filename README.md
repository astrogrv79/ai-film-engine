# AI Film Engine

## Cinematic Shorts with Google Vids

This recipe recreates the production path used for **Firefly in the Storm**: original moving footage, one character design across shots, Hindi narration, and mobile-safe English captions. The default is a 16-second vertical Short at 1080 × 1920 and 24 fps. Existing V6 modes are unchanged.

**Where the work happens:** Google Vids creates the footage and voice in the signed-in editor, using the account's included allowance. The repo prepares the prompts, checks the 1080p source, mixes the separate Hindi voice with the original effects, burns in the English captions, and verifies the final MP4. The repo does not log in to Google, make any paid API call, silently fall back to V6, upload a video, or publish it. [Google Vids model and plan availability](https://support.google.com/docs/answer/16143507?hl=en) and [Omni API pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-omni-1.2-flash) are separate.

### Run a new Short

Requires Python 3.10+ and FFmpeg with FFprobe, libass, libx264, and DejaVu Sans. The commands do not need a Google API key.

1. Copy `presets/example.google-vids.json` into a private working folder as your brief. Change the title, visual style, fixed character description, setting, opening action, continuation, Hindi narration, and timed English cues. `narration_edits` is optional. To move a line, set a source interval with `start` and `end`, and its destination time with `at` (all in seconds). Omit it if the voice is already timed well.
2. Make the plan locally:

   ```bash
   python google_vids_short.py plan --brief .jobs/brief.json > .jobs/vids-plan.json
   ```

3. In the signed-in Google Vids editor, set **Omni → 1080p → Portrait → 8 seconds**. Use the first prompt with **Create**, then use **Extend** on that result with the continuation prompt. Save the resulting **combined 16-second** clip without the separately generated voice. Generate the Hindi script with **Dori** and save it as a separate WAV or other supported local audio file. Review both in the signed-in workspace. If sign-in or included quota runs out, stop rather than using the paid API.
4. Finish the local export:

   ```bash
   python google_vids_short.py finish --brief .jobs/brief.json \
     --picture .jobs/visuals.mp4 --voice .jobs/voice.wav \
     --output output-google-vids/short.mp4
   ```

5. Play the rendered MP4. Check the first second for an action hook, verify that the character actually moves rather than a camera just panning, check the transition and character continuity, and listen for clear narration while comparing the English captions. The automated freeze check catches a long literal hold near the opening; it is **not** a substitute for reviewing the motion. The adjacent `.qc.json` records technical checks.

The **Google Vids Cinematic Short (no paid API)** GitHub Actions job runs the recipe against synthetic fixtures only. This repository is public: keep real media, private briefs, sign-in cookies and credentials out of source control and Actions artifacts. For a new topic, the signed-in browser step can be handled by the operator or their authorized assistant; GitHub Actions alone cannot generate clips from a Google Vids subscription.
