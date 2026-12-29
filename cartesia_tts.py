"""Cartesia TTS helper. Reads CARTESIA_API_KEY from env; never prints it.
synth(text, voice_id, out_mp3, out_json, **opts) makes one clip with word timestamps.
The JSON keeps the ElevenLabs alignment shape (characters + start/end times) so the
existing reel renderers read it unchanged, and adds a "words" list."""
import base64, json, os, re, subprocess, urllib.request, urllib.error

API = "https://api.cartesia.ai"
VERSION = os.environ.get("CARTESIA_VERSION", "2026-08-14")
SR = 44100
# ElevenLabs v3 audio tags like [excited] mean nothing to Cartesia; strip them and map to an emotion.
TAG = re.compile(r"\[[^\]]{1,30}\]")
EMO = {"excited": "excited", "shouting": "excited", "happy": "happy", "cheerful": "happy",
       "laughs": "happy", "calm": "calm", "whispers": "calm", "sad": "sad", "angry": "angry",
       "serious": "neutral", "curious": "curious", "surprised": "surprised"}


def _headers(extra=None):
    h = {"Authorization": "Bearer " + os.environ["CARTESIA_API_KEY"],
         "Cartesia-Version": VERSION, "Content-Type": "application/json"}
    h.update(extra or {})
    return h


def clean(text):
    tags = [t.strip("[]").lower() for t in TAG.findall(text)]
    emo = next((EMO[t] for t in tags if t in EMO), None)
    return re.sub(r"\s{2,}", " ", TAG.sub(" ", text)).strip(), emo


def list_voices(language="hi", limit=100):
    req = urllib.request.Request(f"{API}/voices?language={language}&limit={limit}", headers=_headers())
    j = json.loads(urllib.request.urlopen(req, timeout=60).read())
    return j.get("data", j) if isinstance(j, dict) else j


def _align(words, starts, ends):
    chars, cs, ce = [], [], []
    for k, (w, s, e) in enumerate(zip(words, starts, ends)):
        if k:
            chars.append(" "); cs.append(s); ce.append(s)
        n = max(len(w), 1); d = (e - s) / n
        for m, ch in enumerate(w):
            chars.append(ch); cs.append(round(s + m * d, 3)); ce.append(round(s + (m + 1) * d, 3))
    return {"characters": chars, "character_start_times_seconds": cs,
            "character_end_times_seconds": ce,
            "words": [{"word": w, "start": s, "end": e} for w, s, e in zip(words, starts, ends)]}


def synth(text, voice_id, out_mp3, out_json=None, model="sonic-3.6", language="hi",
          speed=None, emotion=None, volume=None):
    t, tag_emo = clean(text)
    gc = {}
    if speed: gc["speed"] = speed
    if volume: gc["volume"] = volume
    if emotion or tag_emo: gc["emotion"] = emotion or tag_emo
    body = {"model_id": model, "transcript": t, "voice": {"id": voice_id},
            "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": SR},
            "add_timestamps": True}
    if language: body["language"] = language
    if gc: body["generation_config"] = gc
    req = urllib.request.Request(f"{API}/tts/sse", data=json.dumps(body).encode(),
                                 headers=_headers({"Accept": "text/event-stream"}))
    pcm, W, S, E = bytearray(), [], [], []
    with urllib.request.urlopen(req, timeout=180) as r:
        for raw in r:
            line = raw.decode("utf8", "ignore").strip()
            if not line.startswith("data:"):
                continue
            ev = json.loads(line[5:].strip() or "{}")
            k = ev.get("type")
            if k == "chunk" and ev.get("data"):
                pcm += base64.b64decode(ev["data"])
            elif k == "timestamps":
                wt = ev.get("word_timestamps") or {}
                W += wt.get("words", []); S += wt.get("start", []); E += wt.get("end", [])
            elif k == "error":
                raise RuntimeError(f"{ev.get('error_code')}: {ev.get('message')}")
            if ev.get("done"):
                break
    if not pcm:
        raise RuntimeError("no audio returned")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1",
                    "-i", "pipe:0", "-b:a", "128k", out_mp3], input=bytes(pcm), check=True)
    if out_json:
        json.dump(_align(W, S, E), open(out_json, "w"), ensure_ascii=False)
    return {"seconds": round(len(pcm) / 2 / SR, 2), "emotion": gc.get("emotion")}
