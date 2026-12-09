"""Reuse the five verified V5 test illustrations; synthesize narration locally."""
import argparse, asyncio, json
from pathlib import Path
import numpy as np
import render_v5 as v
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--voice", choices=["Male","Female"],default="Male")
    args=p.parse_args()
    for i in range(1,6):
        if not (v.O/f"scene-{i:02d}.png").is_file():
            raise SystemExit("Missing source illustration; rerun the original development fixture.")
    import torch
    torch.set_num_threads(4)
    speech,timing,voice=asyncio.run(v.speech("Kokoro",args.voice))
    if not np.isfinite(speech).all() or np.sqrt(np.mean(speech**2)) < .015:
        raise RuntimeError("Narration quality gate failed")
    v.score_and_fx(speech)
    v.render(timing)
    (v.O/"settings.json").write_text(json.dumps({"voice":voice,"tts":"Kokoro CPU","illustrations":"V5 Stable Diffusion development fixture","animation":"camera moves and atmospheric effects","paid_api_calls":0,"duration":v.D},indent=2))
if __name__=="__main__":
    main()
