# -*- coding: utf-8 -*-
"""
Transcribe Chinese lecture audio with funASR + SenseVoiceSmall + FSMN VAD.
SenseVoiceSmall is Alibaba's multilingual ASR (best for zh CN content),
~10x faster than whisper-medium on CPU and ships SOTA Mandarin WER.

Pipeline:
  audio -> FSMN VAD chunks -> SenseVoiceSmall per chunk -> aggregate with timestamps
Outputs: .txt (with [HH:MM:SS] timestamps), .srt, .json
"""
import json
import re
import sys
import time
from pathlib import Path

# Disable any HF/MS network calls; everything is cached locally
import os
os.environ["MODELSCOPE_CACHE"] = r"C:/Users/Administrator/.cache/modelscope"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from funasr import AutoModel
from funasr.utils.postprocess_utils import rich_transcription_postprocess

AUDIO = Path(r"D:/feishu/生财/transcripts/高手领航二.mp3")
OUTDIR = AUDIO.parent
STEM = AUDIO.stem
MODEL_DIR = r"C:/Users/Administrator/.cache/modelscope/hub/models/iic/SenseVoiceSmall"
VAD_DIR = r"C:/Users/Administrator/.cache/modelscope/hub/models/iic/speech_fsmn_vad_zh-cn-16k-common-pytorch"

def fmt_ts(ms: float) -> str:
    """milliseconds -> SRT HH:MM:SS,mmm"""
    s_total = max(0.0, ms) / 1000.0
    h = int(s_total // 3600)
    m = int((s_total % 3600) // 60)
    s = int(s_total % 60)
    msec = int(round((s_total - int(s_total)) * 1000))
    if msec == 1000:
        msec = 0; s += 1
    return f"{h:02d}:{m:02d}:{s:02d},{msec:03d}"

def main():
    print(f"[load] model={MODEL_DIR}", flush=True)
    t0 = time.time()
    model = AutoModel(
        model=MODEL_DIR,
        vad_model=VAD_DIR,
        vad_kwargs={"max_single_segment_time": 30000},  # 30s chunks
        device="cpu",
        disable_update=True,
        log_level="WARNING",
    )
    print(f"[load] done in {time.time()-t0:.1f}s", flush=True)

    print(f"[transcribe] audio={AUDIO} (single pass, merge_vad=False for per-segment timestamps)", flush=True)
    t1 = time.time()
    res2 = model.generate(
        input=str(AUDIO),
        cache={},
        language="zh",
        use_itn=True,
        batch_size_s=60,
        merge_vad=False,
    )
    elapsed = time.time() - t1
    print(f"[transcribe] done in {elapsed:.1f}s, segments={len(res2)}", flush=True)

    segments = []
    if not res2:
        print("[error] empty result", flush=True); sys.exit(2)
    if res2:
        first = res2[0]
        print(f"[debug] keys: {list(first.keys())}", flush=True)

    txt_path = OUTDIR / f"{STEM}.txt"
    srt_path = OUTDIR / f"{STEM}.srt"
    json_path = OUTDIR / f"{STEM}.json"

    with open(txt_path, "w", encoding="utf-8") as ftxt, \
         open(srt_path, "w", encoding="utf-8") as fsrt:
        for i, item in enumerate(res2, 1):
            raw = item.get("text", "")
            text = rich_transcription_postprocess(raw).strip()
            # SenseVoice prepends tags like <|zh|><|NEUTRAL|><|Speech|><|withitn|>; postprocess strips them
            ts = item.get("timestamp")
            if ts and len(ts) >= 1:
                start_ms = float(ts[0][0])
                end_ms = float(ts[-1][1])
            else:
                # fallback: estimate from cumulative position
                start_ms = 0.0
                end_ms = 0.0

            segments.append({
                "id": i,
                "start": start_ms / 1000.0,
                "end": end_ms / 1000.0,
                "text": text,
                "raw": raw,
            })

            h = int(start_ms / 1000 // 3600)
            m = int((start_ms / 1000 % 3600) // 60)
            s = int(start_ms / 1000 % 60)
            ftxt.write(f"[{h:02d}:{m:02d}:{s:02d}] {text}\n")
            fsrt.write(f"{i}\n{fmt_ts(start_ms)} --> {fmt_ts(end_ms)}\n{text}\n\n")

    with open(json_path, "w", encoding="utf-8") as fj:
        json.dump({
            "audio": str(AUDIO),
            "model": "SenseVoiceSmall + FSMN-VAD",
            "language": "zh",
            "duration_sec": 6646.085,
            "transcribe_elapsed_sec": time.time() - t1,
            "segments": segments,
        }, fj, ensure_ascii=False, indent=2)

    total = time.time() - t1
    audio_dur = 6646.085
    rtf = total / audio_dur
    print(f"[done] segments={len(segments)} elapsed={total:.0f}s rtf={rtf:.3f}x", flush=True)
    print(f"[out] {txt_path}", flush=True)
    print(f"[out] {srt_path}", flush=True)
    print(f"[out] {json_path}", flush=True)

if __name__ == "__main__":
    main()
