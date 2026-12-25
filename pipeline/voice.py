"""Urdu voiceover for the reels: Google's speech model with the free GEMINI_API_KEY (GitHub only, see voice.yml).
Run: python -m pipeline.voice reels/pe-ratio.json out/voice -> one WAV per take. The key is never printed."""
from __future__ import annotations

import base64
import json
import os
import sys
import time
from pathlib import Path

import requests

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview")


def _audio(node):
    """The first long base64 'data' field anywhere in the answer."""
    if isinstance(node, dict):
        if isinstance(node.get("data"), str) and len(node["data"]) > 2000:
            return node["data"]
        node = list(node.values())
    if isinstance(node, list):
        for x in node:
            a = _audio(x)
            if a:
                return a
    return None


def speak(text: str, voice: str, style: str, key: str) -> tuple[bytes | None, str]:
    why = ""
    for model in MODELS:
        body = {"model": model, "input": [{"type": "user_input", "content": [{"type": "text", "text": text, "annotations": [{"type": "speech_metadata", "style": style}]}]}],
                "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": voice}]}}
        r = requests.post(URL, json=body, headers={"x-goog-api-key": key}, timeout=180)
        a = _audio(r.json()) if r.ok else None
        if a:
            return base64.b64decode(a), model
        try:
            why += f"{model}: {r.status_code} {r.json().get('error', {}).get('message', 'no audio')[:300]} | "
        except (ValueError, AttributeError):
            why += f"{model}: {r.status_code} | "
        time.sleep(5)
    return None, why.replace(key, "***")


def main(spec: Path, out: Path) -> int:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    d = json.loads(spec.read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    ok = 0
    for i, t in enumerate(d["takes"]):
        if i:
            time.sleep(22)                             # free quota: a few requests a minute
        wav, note = speak(d[t["script"]], t["voice"], t.get("style", d.get("style", "")), key)
        name = f"{spec.stem}-{t['voice']}-{t['script']}.wav"
        if wav:
            (out / name).write_bytes(wav)
            ok += 1
        print(name, len(wav or b""), note, flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
