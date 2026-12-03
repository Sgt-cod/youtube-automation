"""Transcreve o video localmente com faster-whisper (sem custo, sem API)."""
import argparse
import json
import os
import time

from faster_whisper import WhisperModel

TRANSCRIPTS_DIR = "transcripts"
# Modelos disponiveis (do menor/rapido ao maior/preciso):
# tiny, base, small, medium, large-v3
MODEL_SIZE = os.environ.get("WHISPER_MODEL_SIZE", "small")
# beam_size: 5 e o padrao do faster-whisper. 1 (busca gulosa) e ~2-3x mais rapido na CPU,
# com perda pequena de precisao. Util para videos muito longos.
BEAM_SIZE = int(os.environ.get("WHISPER_BEAM_SIZE", 5))
PROGRESS_EVERY_SECONDS = 600  # loga a cada 10 min de audio transcrito


def _fmt(seconds: float) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h}h{m:02d}min" if h else f"{m}min{s:02d}s"


def transcribe(video_path: str, video_id: str) -> str:
    os.makedirs(TRANSCRIPTS_DIR, exist_ok=True)
    model = WhisperModel(MODEL_SIZE, device="auto", compute_type="int8")
    segments, info = model.transcribe(
        video_path, language="pt", vad_filter=True, word_timestamps=True,
        beam_size=BEAM_SIZE,
    )
    total = info.duration or 0
    print(f"Transcrevendo {_fmt(total)} de audio (modelo {MODEL_SIZE}, beam {BEAM_SIZE})...", flush=True)
    started, next_report = time.time(), PROGRESS_EVERY_SECONDS
    result = []
    for seg in segments:
        if seg.end >= next_report:
            elapsed = time.time() - started
            done = seg.end / total if total else 0
            eta = f", restam ~{_fmt(elapsed / done - elapsed)}" if done > 0.02 else ""
            print(f"  ... {_fmt(seg.end)} de {_fmt(total)} ({done:.0%}), decorrido {_fmt(elapsed)}{eta}", flush=True)
            next_report = seg.end + PROGRESS_EVERY_SECONDS
        words = [
            {"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word.strip()}
            for w in (seg.words or [])
        ]
        result.append({
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
            "words": words,  # usado para legendas estilo karaoke (poucas palavras por vez)
        })
    print(f"Transcricao concluida em {_fmt(time.time() - started)}.", flush=True)
    out_path = os.path.join(TRANSCRIPTS_DIR, f"{video_id}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return out_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--video-path", required=True)
    args = parser.parse_args()
    out_path = transcribe(args.video_path, args.video_id)
    print(f"[OK] Transcricao salva em {out_path}")
    return out_path


if __name__ == "__main__":
    main()
