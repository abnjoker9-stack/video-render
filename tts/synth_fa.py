"""Persian TTS on CPU with Chatterbox + ramin-mahmoodi/Chatterbox-Persian-Expressive (MIT).
Default voice, or an audio prompt per job. Jobs may give "segments" (per-segment exaggeration + pause_after)."""
import argparse, json, os, sys, time
import numpy as np, torch, soundfile as sf
from safetensors.torch import load_file
from huggingface_hub import hf_hub_download

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from persian_tts_engine import patch_chatterbox_runtime, normalize_fa, chunk_persian_paragraphs

SR = 24000
torch.set_num_threads(os.cpu_count() or 4)


def load_model():
    patch_chatterbox_runtime()
    from chatterbox import mtl_tts
    t0 = time.time()
    model = mtl_tts.ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    ckpt = hf_hub_download("ramin-mahmoodi/Chatterbox-Persian-Expressive", "t3_fa_expressive.safetensors")
    sd = load_file(ckpt, device="cpu")
    sd = {k: v for k, v in sd.items() if not k.startswith("patched_model.")}
    model.t3.load_state_dict(sd, strict=True)
    model.t3.eval()
    print(f"model loaded in {time.time()-t0:.1f}s", flush=True)
    import copy
    model._default_conds = copy.deepcopy(model.conds)
    return model


def prep_prompt(spec, max_sec=8.0):
    max_sec = float(os.environ.get("PROMPT_MAX_SEC", max_sec))
    """spec: 'hf:<path in model repo>' or a local wav path. Returns trimmed temp wav path."""
    if spec.startswith("hf:"):
        spec = hf_hub_download("ramin-mahmoodi/Chatterbox-Persian-Expressive", spec[3:])
    w, sr = sf.read(spec, dtype="float32")
    if w.ndim > 1:
        w = w.mean(axis=1)
    nz = np.where(np.abs(w) > 0.01)[0]
    if len(nz):
        w = w[nz[0]:]
    w = w[:int(max_sec * sr)]
    f = int(0.02 * sr); w[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    out = "/tmp/prompt_" + os.path.basename(spec)
    sf.write(out, w, sr)
    print(f"  prompt {out}: {len(w)/sr:.2f}s", flush=True)
    return out


@torch.inference_mode()
def synth(model, text, exaggeration=0.5, cfg_weight=0.5, temperature=0.6, repetition_penalty=1.6, seed=1234, prompt=None):
    import copy
    if prompt:
        model.prepare_conditionals(prep_prompt(prompt), exaggeration=exaggeration)
    else:
        model.conds = copy.deepcopy(model._default_conds)
    if isinstance(text, list):  # segments: [{"text", "exaggeration", "pause_after"}], one generate each
        chunks = [(normalize_fa(sg["text"]), False) for sg in text]
        seg_ex = [float(sg.get("exaggeration", exaggeration)) for sg in text]
        seg_pause = [float(sg.get("pause_after", 0.35)) for sg in text]
    else:
        text = normalize_fa(text)
        chunks = chunk_persian_paragraphs(text, max_chars=125, min_chars=40)
        seg_ex = [exaggeration] * len(chunks)
        seg_pause = [None] * len(chunks)
    parts, info = [], []
    fade = int(0.012 * SR)
    for i, (ch, pend) in enumerate(chunks):
        if seed is not None:
            torch.manual_seed(seed + i)
        t0 = time.time()
        wav = model.generate(ch, language_id=None, exaggeration=seg_ex[i], cfg_weight=cfg_weight,
                             temperature=temperature, repetition_penalty=repetition_penalty)
        w = wav.squeeze().cpu().numpy().astype(np.float32)
        nz = np.where(np.abs(w) > 0.008)[0]
        if len(nz):
            w = w[max(0, nz[0] - int(0.025 * SR)):min(len(w), nz[-1] + int(0.06 * SR))].copy()
        if len(w) > 2 * fade:
            w[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
            w[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        d = len(w) / SR
        info.append({"chunk": ch, "chars": len(ch), "exaggeration": seg_ex[i], "sec": round(d, 2), "gen_s": round(time.time() - t0, 1)})
        print(f"  chunk {i+1}/{len(chunks)} {len(ch)}ch -> {d:.2f}s audio in {time.time()-t0:.1f}s", flush=True)
        parts.append(w)
        if i < len(chunks) - 1:
            pz = seg_pause[i] if seg_pause[i] is not None else (0.45 if pend else 0.32)
            parts.append(np.zeros(int(pz * SR), dtype=np.float32))
    full = np.concatenate(parts) if parts else np.zeros(SR // 2, dtype=np.float32)
    pk = float(np.max(np.abs(full)))
    if pk > 0.01:
        full = full * (0.9 / pk)
    return full, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", default="")
    ap.add_argument("--text", default="")
    ap.add_argument("--text_file", default="")
    ap.add_argument("--exaggeration", type=float, default=0.5)
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--cfg_weight", type=float, default=0.5)
    ap.add_argument("--name", default="output")
    ap.add_argument("--out", default="tts/out")
    a = ap.parse_args()
    if a.jobs:
        jobs = json.load(open(a.jobs, encoding="utf-8"))
        if isinstance(jobs, dict):  # {"text":..., settings..., "voices": [{"name","prompt"}]}
            base = {k: v for k, v in jobs.items() if k != "voices"}
            jobs = [dict(base, **v) for v in jobs["voices"]]
    else:
        text = open(a.text_file, encoding="utf-8").read() if a.text_file else a.text
        jobs = [{"name": a.name, "text": text, "exaggeration": a.exaggeration,
                 "temperature": a.temperature, "cfg_weight": a.cfg_weight}]
    os.makedirs(a.out, exist_ok=True)
    model = load_model()
    report = []
    for j in jobs:
        t0 = time.time()
        print(f"job {j['name']}", flush=True)
        if j.get("prompt_max_sec"):
            os.environ["PROMPT_MAX_SEC"] = str(j["prompt_max_sec"])
        wav, info = synth(model, j.get("segments") or j["text"], j.get("exaggeration", 0.5), j.get("cfg_weight", 0.5),
                          j.get("temperature", 0.6), j.get("repetition_penalty", 1.6), j.get("seed", 1234), j.get("prompt"))
        p = os.path.join(a.out, j["name"] + ".wav")
        sf.write(p, wav, SR)
        r = {k: v for k, v in j.items() if k not in ("text", "segments")}
        r.update(file=p, duration=round(len(wav) / SR, 2), gen_seconds=round(time.time() - t0, 1), chunks=info)
        report.append(r)
        print(f"  -> {p} {r['duration']}s (took {r['gen_seconds']}s)", flush=True)
    json.dump(report, open(os.path.join(a.out, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
