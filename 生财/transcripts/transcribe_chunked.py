# -*- coding: utf-8 -*-
"""分块 + 增量写入版 SenseVoice 转录。

策略:
- 用 ffmpeg 把 mp3 按 10 分钟硬切成 N 段 (chunk_000.mp3 ... chunk_NNN.mp3)
- 每个 chunk 独立送 SenseVoice transcribe
- 每个 chunk 跑完就把 segments 追加到 .txt/.srt, 同时单独存 chunk_NNN.json
- 全部结束后合并出最终 .json
- 中途崩了, 已写的 chunk_NNN.json 仍在, 重启脚本会跳过已完成 chunk

为什么不用 funASR 自带的长音频 VAD 分段:
- funASR `model.generate()` 是 batch API, 内部分块但只在最后一次性返回, 无回调
- 上次跑 84 分钟死前没写出任何文件, 全量丢失
- 外部分块 + 每段落盘是最稳的写法
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

# 走离线, 防 HF/ModelScope 网络抖动
os.environ["MODELSCOPE_CACHE"] = r"C:/Users/Administrator/.cache/modelscope"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from funasr import AutoModel
from funasr.utils.postprocess_utils import rich_transcription_postprocess

AUDIO = Path(r"D:/feishu/生财/transcripts/高手领航二.mp3")
OUTDIR = AUDIO.parent
STEM = AUDIO.stem
CHUNK_DIR = OUTDIR / "chunks"
CHUNK_DIR.mkdir(exist_ok=True)
CHUNK_SECONDS = 600  # 10 分钟一块

MODEL_DIR = r"C:/Users/Administrator/.cache/modelscope/hub/models/iic/SenseVoiceSmall"
VAD_DIR = r"C:/Users/Administrator/.cache/modelscope/hub/models/iic/speech_fsmn_vad_zh-cn-16k-common-pytorch"


def get_duration_seconds(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nokey=1:noprint_wrappers=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def split_audio(audio: Path, chunk_seconds: int) -> list[Path]:
    """切音频 -> 返回 chunk 路径列表 (按顺序). 已存在的不重切."""
    dur = get_duration_seconds(audio)
    n_chunks = int(dur // chunk_seconds) + (1 if dur % chunk_seconds > 0.5 else 0)
    chunks: list[Path] = []
    for i in range(n_chunks):
        out = CHUNK_DIR / f"chunk_{i:03d}.mp3"
        chunks.append(out)
        if out.exists() and out.stat().st_size > 1000:
            continue
        start = i * chunk_seconds
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-ss", str(start), "-t", str(chunk_seconds),
             "-i", str(audio), "-c", "copy", str(out)],
            check=True,
        )
        print(f"[split] chunk {i:03d}: start={start}s -> {out.name} ({out.stat().st_size/1024:.0f}kb)", flush=True)
    return chunks


def fmt_ts(seconds: float) -> str:
    if seconds is None:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms == 1000:
        ms = 0; s += 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def transcribe_one_chunk(model: AutoModel, chunk_path: Path, chunk_idx: int, chunk_offset_s: float) -> list[dict]:
    """转一段, 返回带绝对时间戳的 segments. 段内时间戳是相对的, 这里加上 offset."""
    res = model.generate(
        input=str(chunk_path),
        cache={},
        language="zh",
        use_itn=True,
        batch_size_s=60,
        merge_vad=False,
    )
    segments: list[dict] = []
    for i, item in enumerate(res):
        raw = item.get("text", "")
        text = rich_transcription_postprocess(raw).strip()
        ts = item.get("timestamp") or []
        if ts:
            rel_start = float(ts[0][0]) / 1000.0
            rel_end = float(ts[-1][1]) / 1000.0
        else:
            rel_start = rel_end = 0.0
        segments.append({
            "chunk": chunk_idx,
            "id_in_chunk": i,
            "start": chunk_offset_s + rel_start,
            "end": chunk_offset_s + rel_end,
            "text": text,
            "raw": raw,
        })
    return segments


def main() -> int:
    t_start = time.time()

    print(f"[init] audio={AUDIO}", flush=True)
    dur = get_duration_seconds(AUDIO)
    print(f"[init] duration={dur:.1f}s ({dur/60:.1f} min)", flush=True)

    chunks = split_audio(AUDIO, CHUNK_SECONDS)
    print(f"[init] {len(chunks)} chunks ready", flush=True)

    print(f"[load] SenseVoiceSmall + FSMN-VAD ...", flush=True)
    t0 = time.time()
    model = AutoModel(
        model=MODEL_DIR,
        vad_model=VAD_DIR,
        vad_kwargs={"max_single_segment_time": 30000},
        device="cpu",
        disable_update=True,
        log_level="WARNING",
    )
    print(f"[load] done in {time.time()-t0:.1f}s", flush=True)

    txt_path = OUTDIR / f"{STEM}.txt"
    srt_path = OUTDIR / f"{STEM}.srt"
    json_path = OUTDIR / f"{STEM}.json"

    # 增量写: 用 append 模式. 重启时先看哪些 chunk 已 done, 跳过.
    all_segments: list[dict] = []
    next_srt_idx = 1

    # 如果已存在最终 txt/srt 但本次重启, 先看 chunk_done 标记决定是续跑还是重跑
    done_marker = OUTDIR / ".chunks_done"
    done = set()
    if done_marker.exists():
        done = set(int(x) for x in done_marker.read_text().split() if x.strip())
        print(f"[resume] {len(done)} chunks already done: {sorted(done)}", flush=True)
        # 续跑模式: 把已存的最终文件保留, 用 append
        mode = "a"
    else:
        mode = "w"
        # 全新开始: 不 unlink (避免另一进程占着文件时崩),
        # open(..., 'w') 自带 truncate, 如果真有别人占着会在这一步就清楚抛错.

    ftxt = open(txt_path, mode, encoding="utf-8")
    fsrt = open(srt_path, mode, encoding="utf-8")

    try:
        for i, chunk in enumerate(chunks):
            if i in done:
                print(f"[chunk {i:03d}] SKIP (done)", flush=True)
                # 把它的 json 读进来, 用于最终 merge
                cj = OUTDIR / f"chunk_{i:03d}.json"
                if cj.exists():
                    all_segments.extend(json.loads(cj.read_text(encoding="utf-8")))
                    next_srt_idx += len(all_segments) - sum(1 for s in all_segments if s["chunk"] != i)
                continue

            offset = i * CHUNK_SECONDS
            print(f"[chunk {i:03d}] start (offset={offset}s)", flush=True)
            t_ck = time.time()
            try:
                segs = transcribe_one_chunk(model, chunk, i, offset)
            except Exception as e:
                print(f"[chunk {i:03d}] FAIL: {e}", flush=True)
                continue

            # 写 txt + srt + 单 chunk json
            for s in segs:
                h = int(s["start"] // 3600)
                m = int((s["start"] % 3600) // 60)
                sec = int(s["start"] % 60)
                ftxt.write(f"[{h:02d}:{m:02d}:{sec:02d}] {s['text']}\n")
                fsrt.write(f"{next_srt_idx}\n{fmt_ts(s['start'])} --> {fmt_ts(s['end'])}\n{s['text']}\n\n")
                next_srt_idx += 1
            ftxt.flush(); fsrt.flush()

            (OUTDIR / f"chunk_{i:03d}.json").write_text(
                json.dumps(segs, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            done.add(i)
            done_marker.write_text(" ".join(str(x) for x in sorted(done)), encoding="utf-8")

            all_segments.extend(segs)

            elapsed = time.time() - t_ck
            print(f"[chunk {i:03d}] DONE in {elapsed:.0f}s ({len(segs)} segs, rtf={elapsed/CHUNK_SECONDS:.2f}x)", flush=True)
    finally:
        ftxt.close()
        fsrt.close()

    # 最终合并 json
    with open(json_path, "w", encoding="utf-8") as fj:
        json.dump({
            "audio": str(AUDIO),
            "model": "SenseVoiceSmall + FSMN-VAD",
            "language": "zh",
            "duration_sec": dur,
            "chunk_seconds": CHUNK_SECONDS,
            "n_chunks": len(chunks),
            "transcribe_elapsed_sec": time.time() - t_start,
            "segments": all_segments,
        }, fj, ensure_ascii=False, indent=2)

    total = time.time() - t_start
    print(f"[done] {len(all_segments)} segments, elapsed={total:.0f}s ({total/60:.1f} min), rtf={total/dur:.3f}x", flush=True)
    print(f"[out] {txt_path}", flush=True)
    print(f"[out] {srt_path}", flush=True)
    print(f"[out] {json_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
