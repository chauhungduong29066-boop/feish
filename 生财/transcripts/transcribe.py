# -*- coding: utf-8 -*-
"""
Transcribe Chinese lecture audio with faster-whisper.
CPU mode (no CUDA), int8 compute type for speed.
Outputs: .txt, .srt, .json with timestamps.
"""
import json
import sys
import time
from pathlib import Path

from faster_whisper import WhisperModel

AUDIO = Path(r"D:/feishu/生财/transcripts/高手领航二.mp3")
OUTDIR = AUDIO.parent
STEM = AUDIO.stem
MODEL_NAME = "medium"  # cached locally; ~3x faster than large-v3, near-equal CJK accuracy.
# large-v3 beam=5 was 6.89x rtf (ETA 12h); turbo download timed out on HF (CN network).
# medium + beam=1 should land at ~1-1.5x rtf -> ~2-3h for 1h50m audio.
BEAM_SIZE = 1  # greedy decode; beam=5 doubles cost with marginal CJK gain

def fmt_ts(seconds: float) -> str:
    """SRT timestamp HH:MM:SS,mmm"""
    if seconds is None:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms == 1000:
        ms = 0
        s += 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def main():
    print(f"[load] model={MODEL_NAME} device=cpu compute_type=int8", flush=True)
    t0 = time.time()
    # local_files_only avoids any HF network call (CN connectivity is unreliable for HF)
    model = WhisperModel(
        MODEL_NAME, device="cpu", compute_type="int8", cpu_threads=0,
        local_files_only=True,
    )
    print(f"[load] done in {time.time()-t0:.1f}s", flush=True)

    print(f"[transcribe] audio={AUDIO}", flush=True)
    t1 = time.time()
    segments_iter, info = model.transcribe(
        str(AUDIO),
        language="zh",
        beam_size=BEAM_SIZE,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=500),
        condition_on_previous_text=False,  # avoid long-video drift / repetition hallucination
        temperature=0.0,
        word_timestamps=False,
    )
    print(f"[info] language={info.language} prob={info.language_probability:.2f} duration={info.duration:.1f}s", flush=True)

    segments = []
    txt_path = OUTDIR / f"{STEM}.txt"
    srt_path = OUTDIR / f"{STEM}.srt"
    json_path = OUTDIR / f"{STEM}.json"

    # Stream segments; write incrementally so a crash doesn't lose everything
    with open(txt_path, "w", encoding="utf-8") as ftxt, \
         open(srt_path, "w", encoding="utf-8") as fsrt:
        idx = 0
        for seg in segments_iter:
            idx += 1
            text = (seg.text or "").strip()
            entry = {
                "id": idx,
                "start": float(seg.start) if seg.start is not None else 0.0,
                "end": float(seg.end) if seg.end is not None else 0.0,
                "text": text,
            }
            segments.append(entry)

            # TXT line: [HH:MM:SS] text
            h = int(entry["start"] // 3600)
            m = int((entry["start"] % 3600) // 60)
            s = int(entry["start"] % 60)
            ftxt.write(f"[{h:02d}:{m:02d}:{s:02d}] {text}\n")
            ftxt.flush()

            # SRT block
            fsrt.write(f"{idx}\n{fmt_ts(entry['start'])} --> {fmt_ts(entry['end'])}\n{text}\n\n")
            fsrt.flush()

            if idx % 20 == 0:
                elapsed = time.time() - t1
                done_audio = entry["end"]
                rtf = elapsed / max(done_audio, 1.0)
                eta = (info.duration - done_audio) * rtf
                print(f"[seg {idx:4d}] t={entry['start']:.0f}s elapsed={elapsed:.0f}s rtf={rtf:.2f}x ETA={eta:.0f}s", flush=True)

    # JSON dump
    with open(json_path, "w", encoding="utf-8") as fj:
        json.dump({
            "audio": str(AUDIO),
            "model": MODEL_NAME,
            "language": info.language,
            "language_probability": info.language_probability,
            "duration_sec": info.duration,
            "transcribe_elapsed_sec": time.time() - t1,
            "segments": segments,
        }, fj, ensure_ascii=False, indent=2)

    total = time.time() - t1
    print(f"[done] segments={len(segments)} elapsed={total:.0f}s rtf={total/info.duration:.2f}x", flush=True)
    print(f"[out] {txt_path}", flush=True)
    print(f"[out] {srt_path}", flush=True)
    print(f"[out] {json_path}", flush=True)

if __name__ == "__main__":
    main()
