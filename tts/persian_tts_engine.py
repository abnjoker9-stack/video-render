import os
import re
import numpy as np
import torch
from safetensors.torch import load_file
from chatterbox import mtl_tts

try:
    from num2fawords import words as num2words
except Exception:
    num2words = None


def patch_chatterbox_runtime():
    """Apply verified production patches for Chatterbox Persian inference:
    1. Fix official 2x (80ms) premature EOS cutoff bug -> 6x (240ms) true stuck-loop guard.
    2. Fix official punc_norm() missing Persian question mark '؟' (U+061F) in sentence_enders
       so it stops appending a stray '.' after Persian questions ('میشه؟.' -> 'میشه؟').
    """
    import chatterbox.models.t3.inference.alignment_stream_analyzer as asa_mod
    asa_path = asa_mod.__file__
    code = open(asa_path, "r", encoding="utf-8").read()
    old_snip = "len(self.generated_tokens) >= 3 and\n            len(set(self.generated_tokens[-2:])) == 1"
    new_snip = "len(self.generated_tokens) >= 6 and\n            len(set(self.generated_tokens[-6:])) == 1"
    if old_snip in code:
        open(asa_path, "w", encoding="utf-8").write(code.replace(old_snip, new_snip))

    mtl_path = mtl_tts.__file__
    mcode = open(mtl_path, "r", encoding="utf-8").read()
    old_enders = 'sentence_enders = {".", "!", "?", "-", ",","、","，","。","？","！"}'
    new_enders = 'sentence_enders = {".", "!", "?", "؟", "؛", "-", ",","、","，","。","？","！"}'
    if old_enders in mcode:
        open(mtl_path, "w", encoding="utf-8").write(mcode.replace(old_enders, new_enders))
    # Also hot-patch in-memory punc_norm for current process
    _orig_punc_norm = mtl_tts.punc_norm
    def _persian_punc_norm(text: str) -> str:
        res = _orig_punc_norm(text)
        if res.endswith(("؟.", "؛.")):
            res = res[:-1]
        return res
    mtl_tts.punc_norm = _persian_punc_norm


class PersianEzafeTagger:
    """Fast Persian Ezafe Tagger (abreza/persian-ezafe-albert, ~45MB ALBERT)."""

    _PUNCT_END = set(".,!؟?؛:،»)\"']")
    _DIACRITICS = set("\u064e\u064f\u0650\u0651\u0654")

    def __init__(self, device: str = "cuda", model_id: str = "abreza/persian-ezafe-albert"):
        from transformers import AutoTokenizer, AutoModelForTokenClassification, pipeline
        self.tok = AutoTokenizer.from_pretrained(model_id)
        self.mod = AutoModelForTokenClassification.from_pretrained(model_id)
        dev_idx = 0 if (device.startswith("cuda") and torch.cuda.is_available()) else -1
        if dev_idx == 0:
            self.mod = self.mod.cuda()
        self.mod.eval()
        self.pipe = pipeline(
            "token-classification",
            model=self.mod,
            tokenizer=self.tok,
            aggregation_strategy="simple",
            device=dev_idx,
        )

    @torch.inference_mode()
    def annotate(self, text: str, threshold: float = 0.78) -> str:
        """Insert Persian ezafe diacritic (ِ / ٔ) accurately while preserving all user diacritics & punctuation."""
        if not text or not text.strip():
            return text
        # Process per line/sentence so BERT never exceeds 512 tokens on long audiobooks
        lines = text.split("\n")
        out_lines = []
        for line in lines:
            if not line.strip():
                out_lines.append(line)
                continue
            # Split long lines into <= 350 char pieces at spaces
            words_pos = [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"\S+", line)]
            if not words_pos:
                out_lines.append(line)
                continue
            preds = self.pipe(line)
            # abreza/persian-ezafe-albert uses 'NEEDS_EZAFE' and groups consecutive ezafe words (e.g. 'قیمت بلیت قطار')
            ez_word_ends = set()
            for r in preds:
                ent = str(r.get("entity_group", r.get("entity", ""))).upper()
                if ent in ("NEEDS_EZAFE", "EZ", "B-EZ", "I-EZ", "LABEL_1", "1", "E") and float(r.get("score", 0.0)) >= threshold:
                    s_pos, e_pos = int(r["start"]), int(r["end"])
                    for ws, we, wtxt in words_pos:
                        # Any word overlapping the NEEDS_EZAFE span (excluding tiny 1-char overlaps) gets ezafe
                        if ws < e_pos and we > s_pos:
                            ez_word_ends.add((ws, we))
            if not ez_word_ends:
                out_lines.append(line)
                continue
            # Rebuild line from right to left so character offsets remain valid
            chars = list(line)
            for ws, we in sorted(ez_word_ends, reverse=True):
                wtxt = line[ws:we]
                if not wtxt or wtxt[-1] in self._PUNCT_END or wtxt[-1] in self._DIACRITICS:
                    continue
                if wtxt.isdigit() or all(c in "۰۱۲۳۴۵۶۷۸۹0123456789" for c in wtxt):
                    continue
                last_ch = wtxt[-1]
                if last_ch in ("ا", "و"):
                    # Open vowel ezafe (e.g. صدایِ) unless word is just "و"
                    if len(wtxt) > 1:
                        chars.insert(we, "ی\u0650")
                elif last_ch == "ه":
                    # Silent-he ezafe (e.g. نسخهٔ / خانهٔ)
                    if len(wtxt) > 1:
                        chars.insert(we, "\u0654")
                else:
                    # Standard consonant / ی ezafe (e.g. کلِ / قرنِ / تاریکیِ / کوه‌هایِ)
                    chars.insert(we, "\u0650")
            out_lines.append("".join(chars))
        return "\n".join(out_lines)


def normalize_fa(text: str) -> str:
    """Commercial Persian normalizer: converts digits -> Persian words, preserves diacritics (َ ِ ُ ّ ٔ) & punctuation."""
    text = text.replace("ي", "ی").replace("ك", "ک").replace("ة", "ه").replace("\u200c", " ")
    text = text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    if num2words is not None:
        def _rep(m):
            try:
                val = int(m.group(0))
                if val < 10**12:
                    return " " + num2words(val) + " "
            except Exception:
                pass
            return " " + m.group(0) + " "
        text = re.sub(r"\d+", _rep, text)
    # Collapse spaces within lines while preserving paragraph newlines
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(lines).strip()


_DIAC_STRIP_RE = re.compile(r"[\u064e\u064f\u0650\u0651\u0654]")


def _base_len(s: str) -> int:
    """Measure spoken text length ignoring diacritics (َ ِ ُ ّ ٔ) so Auto-Ezafe never shrinks chunk budgets."""
    return len(_DIAC_STRIP_RE.sub("", s))


def chunk_persian_paragraphs(text: str, max_chars: int = 105, min_chars: int = 35):
    """Split multi-paragraph Persian text into T3's ultra-clean 3-7s sweet-spot chunks (35..105 base chars).
    Prevents BOTH tiny premature-EOS chunks AND overly long >10s chunks that risk trailing noise.
    Returns list of (chunk_text, is_paragraph_end).
    """
    paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    out = []
    for p_idx, para in enumerate(paragraphs):
        sents = [s.strip() for s in re.findall(r"[^.!؟?؛]+[.!؟?؛]*", para) if s.strip()]
        # Step 1: break any individual sentence > max_chars at commas
        pieces = []
        for s in sents:
            if _base_len(s) <= max_chars:
                pieces.append(s)
            else:
                clauses = [c.strip() for c in re.split(r"(?<=،)", s) if c.strip()]
                cbuf = ""
                for cl in clauses:
                    if cbuf and _base_len(cbuf) + _base_len(cl) + 1 <= max_chars:
                        cbuf = (cbuf + " " + cl).strip()
                    else:
                        if cbuf:
                            pieces.append(cbuf)
                        cbuf = cl
                if cbuf:
                    pieces.append(cbuf)

        # Step 2: greedily pack short pieces so every chunk stays comfortably in 35..105 base chars
        para_chunks = []
        for pc in pieces:
            if para_chunks and (
                _base_len(para_chunks[-1]) < min_chars
                or (_base_len(para_chunks[-1]) + _base_len(pc) + 1 <= 95)
            ) and (_base_len(para_chunks[-1]) + _base_len(pc) + 1 <= max_chars + 10):
                para_chunks[-1] = (para_chunks[-1] + " " + pc).strip()
            else:
                para_chunks.append(pc)

        # Step 3: if final piece is still tiny (< min_chars), attach to previous chunk
        if len(para_chunks) >= 2 and _base_len(para_chunks[-1]) < min_chars:
            para_chunks[-2] = (para_chunks[-2] + " " + para_chunks[-1]).strip()
            para_chunks.pop()

        for ci, ch in enumerate(para_chunks):
            is_p_end = (ci == len(para_chunks) - 1) and (p_idx < len(paragraphs) - 1)
            out.append((ch, is_p_end))
    return out


class PersianCommercialTTS:
    """100% MIT Commercial Persian TTS Engine (Chatterbox T3 V2.5 Commercial Soup + MIT Ezafe Tagger)."""

    def __init__(self, t3_ckpt_path: str, device: str = "cuda", load_ezafe: bool = False):
        patch_chatterbox_runtime()
        self.device = device
        self.model = mtl_tts.ChatterboxMultilingualTTS.from_pretrained(device=device)
        sd = load_file(t3_ckpt_path, device="cpu")
        sd = {k: v for k, v in sd.items() if not k.startswith("patched_model.")}
        self.model.t3.load_state_dict(sd, strict=True)
        self.model.t3.eval()
        self.sr = 24000
        self._cached_ref = None
        self.ezafe = PersianEzafeTagger(device=device) if load_ezafe else None

    def preprocess(self, text: str, auto_ezafe: bool = False) -> str:
        # Only run automatic Ezafe if explicitly requested; by default keep clean in-distribution Persian
        # while preserving any surgical user-written diacritics (e.g. باوَرِت، کلِ خونه).
        if auto_ezafe:
            if self.ezafe is None:
                self.ezafe = PersianEzafeTagger(device=self.device)
            text = self.ezafe.annotate(text)
        return normalize_fa(text)

    @torch.inference_mode()
    def synthesize(
        self,
        text: str,
        audio_prompt_path: str,
        exaggeration: float = 0.55,
        cfg_weight: float = 0.50,
        temperature: float = 0.60,
        repetition_penalty: float = 1.6,
        min_p: float = 0.05,
        auto_ezafe: bool = False,
        seed: int | None = None,
        return_annotated: bool = False,
    ):
        """Synthesize short OR multi-paragraph Persian text seamlessly.
        Sweet-spot exaggeration:
          - 0.35-0.42: Formal / News / Audiobook
          - 0.50-0.60: Natural Conversational / Assistant
          - 0.65-0.70: Expressive / Dramatic / Exclamatory
        """
        annotated = self.preprocess(text, auto_ezafe=auto_ezafe)
        base_exag = float(min(0.70, max(0.25, exaggeration)))
        chunks = chunk_persian_paragraphs(annotated, max_chars=105, min_chars=35)
        if not chunks:
            empty = np.zeros(self.sr // 2, dtype=np.float32)
            return (empty, annotated) if return_annotated else empty

        if self._cached_ref != audio_prompt_path:
            self.model.prepare_conditionals(audio_prompt_path, exaggeration=base_exag)
            self._cached_ref = audio_prompt_path

        audio_parts = []
        fade_len = int(0.012 * self.sr)

        for idx, (ch_text, is_para_end) in enumerate(chunks):
            # Gentle sweet-spot boost for exclamatory chunks (capped at 0.70 so ezafe stays crisp!)
            if ch_text.endswith("!"):
                seg_exag = min(0.70, base_exag + 0.10)
            elif ch_text.endswith(("؟", "?")):
                seg_exag = min(0.68, base_exag + 0.05)
            else:
                seg_exag = base_exag

            if seed is not None:
                torch.manual_seed(seed + idx)

            wav = self.model.generate(
                ch_text,
                language_id=None,
                audio_prompt_path=None,
                exaggeration=seg_exag,
                cfg_weight=cfg_weight,
                temperature=temperature,
                repetition_penalty=repetition_penalty,
                min_p=min_p,
            )
            w = wav.squeeze().cpu().numpy().astype(np.float32)

            # Trim trailing/leading dead air and apply smooth 12ms micro-fades
            nz = np.where(np.abs(w) > 0.008)[0]
            if len(nz) > 0:
                s_i = max(0, nz[0] - int(0.025 * self.sr))
                e_i = min(len(w), nz[-1] + int(0.045 * self.sr))
                w = w[s_i:e_i].copy()
            if len(w) > 2 * fade_len:
                w[:fade_len] *= np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
                w[-fade_len:] *= np.linspace(1.0, 0.0, fade_len, dtype=np.float32)

            audio_parts.append(w)
            if idx < len(chunks) - 1:
                pause_s = 0.42 if is_para_end else 0.22
                audio_parts.append(np.zeros(int(pause_s * self.sr), dtype=np.float32))

        full_wav = np.concatenate(audio_parts)
        peak = float(np.max(np.abs(full_wav))) if len(full_wav) > 0 else 0.0
        if peak > 0.01:
            full_wav = full_wav * (0.90 / peak)
        return (full_wav, annotated) if return_annotated else full_wav
