# V7 — Google Flow 45-second AI Film Studio

## Build prompt (paste into Flow > Tools > Create Tool)

Build a reusable private-production tool named AI Film Studio V7. Its primary input is one short idea or topic. Defaults: 45 seconds total, portrait 9:16, original cinematic moving footage, Hindi voiceover, English captions, and one final MP4 if supported. Offer a male/female narration selector.

First make an editable production plan: a strong opening hook, a coherent story arc, five 9-second shots (or another supported combination totalling exactly 45 seconds), a consistent subject and environment description, scene-specific camera motion and lighting, a concise Hindi narration that fits the runtime, and accurately translated time-coded English captions. For educational or financial topics avoid unsupported factual or guaranteed-outcome claims.

Use the platform's official native media-generation functions and Omni Flash 1.2, 720p video, one output per shot. Reuse generated reference assets where supported. Generate genuinely animated shots, not still-image pans. Preserve provenance marks. Use natural sound effects and ambience. Show the estimated credit use and request confirmation before generation. Baseline for five 9s shots is 135 Flow credits under the current published pricing; verify actual model settings and price in the UI. Never buy credits, silently switch to a paid API, or automatically regenerate failed shots. Ask before any extra generation. Allow individual failed shots to be retried explicitly.

Upscale each successful shot to 1080p when supported and within the approved budget. Provide ordered shots, a Hindi narration track or script, English SRT captions, and a music/SFX plan. If supported, assemble the five shots into one 45-second vertical MP4 with consistent color, natural audio levels, cinematic music, clear narration, and captions. If any functionality is unavailable in Flow Tools, clearly label it unavailable and provide the corresponding source assets for local FFmpeg finishing. Do not simulate missing capabilities or claim to have exported a finished file. No publishing, Telegram integration, credentials, external paid APIs, or stock footage.

## First benchmark topic

A cinematic Vastu educational short: How to keep the north side of your home clean, bright, and welcoming. Frame Vastu as a traditional belief, not a proven guarantee of income.

## Acceptance criteria

- 45 seconds (within 0.25s), portrait 1080x1920 final output.
- New moving footage, coherent visual continuity, strong opening, no long static holds.
- Clear expressive Hindi narration, intelligible audio mix, English captions.
- No unapproved credit spend; no automatic publishing.
- Human review of the finished video before accepting the generator.

## Current status

This is a build specification, not a completed Flow Tool. Google Flow requires a signed-in eligible account. The existing Google Vids 16-second renderer is unchanged. Native Tool generation, voice, assembly and export must be tested before implementing any missing local finishing steps. 
