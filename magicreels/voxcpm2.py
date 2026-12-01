"""Generate local VoxCPM2 narration through jt-live-whisper on Apple Silicon."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import wave

import numpy as np

from .qwen import plan_segments
from .tts import assemble, sha256, write_json

MODEL_ID = "mlx-community/VoxCPM2-8bit"
MODEL_REVISION = "d52725898a0675703f7f9ddc5a4d1a3cdbb99032"
STEPS = 10
SAMPLE_RATE = 48000
GAP_SECONDS = 0.16


def open_session(voice_id, segments):
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        from jtlw_tts.engine import MLX_MODEL, MLX_MODEL_REV, MlxProvider, Session, get_voice
    except ModuleNotFoundError as exc:
        if exc.name not in ("jtlw_tts", "jtlw_tts.engine"):
            raise
        raise RuntimeError("請依 docs/voxcpm2.md 使用 jt-live-whisper 的 Python 環境。") from exc
    if (MLX_MODEL, MLX_MODEL_REV) != (MODEL_ID, MODEL_REVISION):
        raise RuntimeError("請使用 docs/voxcpm2.md 列出的 jt-live-whisper 與模型版本。")
    provider = MlxProvider(steps=STEPS)
    if reason := provider.unavailable():
        raise RuntimeError(reason)
    voice = get_voice(voice_id)
    reference = {"reference_sha256": sha256(Path(voice["wav"])),
                 "reference_text_sha256": hashlib.sha256(voice["transcript"].encode("utf-8")).hexdigest()}
    session = Session(provider, voice, {}, segments, rate=1.0, steps=STEPS, ahead=None)
    return session.start(), reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--segments", type=Path, required=True, help="JSON array of complete semantic blocks")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--voice", help="Voice ID shown by jt-live-whisper --tts-list")
    parser.add_argument("--plan-only", action="store_true", help="Check semantic blocks without loading the model")
    args = parser.parse_args()
    if not args.plan_only and not args.voice:
        parser.error("生成音檔時須指定 --voice。")

    original = args.script.read_bytes()
    text = original.decode("utf-8")
    if any(marker in text for marker in ("[:", "<|", "{", "}", "\\")):
        parser.error("請提供正常口白稿。")
    rows = plan_segments(text, {}, json.loads(args.segments.read_text(encoding="utf-8")))
    displays = [row["display"] for row in rows]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "display-script.txt").write_bytes(original)
    plan_path = out / "generation-plan.json"
    write_json(plan_path, {"segmentation": "explicit_semantic_blocks",
                           "script_sha256": hashlib.sha256(original).hexdigest(),
                           "model_id": MODEL_ID, "model_revision": MODEL_REVISION, "steps": STEPS,
                           "segment_count": len(rows), "segments": displays})
    print(f"生成計畫：{len(rows)} 個語意段落；{plan_path}", flush=True)
    if args.plan_only:
        return

    paths, spoken = [], []
    raw = out / "raw"
    raw.mkdir()
    session = None
    try:
        session, reference = open_session(args.voice, displays)
        for index in range(len(displays)):
            result = session.get(index, timeout=240)
            if result is None or not result["pcm"] or result["sr"] != SAMPLE_RATE:
                raise ValueError(f"第 {index + 1} 段須為 48 kHz 單聲道 PCM。")
            pcm = result["pcm"]
            samples = np.frombuffer(pcm, dtype="<i2")
            if not np.any(samples) or np.any((samples <= -32767) | (samples >= 32767)):
                raise ValueError(f"第 {index + 1} 段為靜音或含削波。")
            path = raw / f"{index + 1:03}.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
                gap = bytes(2 * round(SAMPLE_RATE * GAP_SECONDS)) if index + 1 < len(displays) else b""
                wav.writeframes(pcm + gap)
            paths.append(path)
            spoken.append(result["spoken"])
            print(f"完成 {index + 1}/{len(displays)} 段", flush=True)
        (out / "synthesis-input.txt").write_text("\n\n".join(spoken) + "\n", encoding="utf-8")
        record = assemble(paths, displays, out, preserve_pcm=True)
        record.update(reference, engine="jt-live-whisper VoxCPM2", model_id=MODEL_ID,
                      model_revision=MODEL_REVISION, steps=STEPS, segment_gap_seconds=GAP_SECONDS,
                      clipped_samples=0, generation_plan_sha256=sha256(plan_path))
        write_json(out / "audio-map.json", record)
    except Exception as error:
        write_json(out / "failure.json", {"error_type": type(error).__name__,
                                         "action": "保留已完成片段。修正原因後使用新輸出目錄。"})
        raise
    finally:
        if session is not None:
            session.stop()
    print(f"試聽：{out / 'narration.mp3'}", flush=True)


if __name__ == "__main__":
    main()
