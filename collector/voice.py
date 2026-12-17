"""Turns Hindi text into an MP3 with a normal male voice, through the free edge-tts package.
Optional. If the package is missing or the service is down, the app falls back to the phone's own voice."""
import os, re, time

VOICE = os.getenv("KAHANI_VOICE") or "hi-IN-MadhurNeural"
PITCH = os.getenv("KAHANI_PITCH") or "+0Hz"
RATE = os.getenv("KAHANI_RATE") or "+10%"
# (speed %, pitch Hz, volume %) added to the base voice for each mood
MOODS = {"excited": (8, 6, 10), "fun": (5, 4, 5), "sad": (-6, -3, -10),
         "worried": (-3, -2, -5), "serious": (-3, -2, 5), "calm": (0, 0, 0)}


def segments(text):
    """'[fun] a [sad] b' -> [('fun', 'a'), ('sad', 'b')]. Neighbours with the same mood are joined."""
    out, mood = [], "calm"
    for part in re.split(r"(\[[A-Za-z ]+\])", text):
        if part.startswith("[") and part.endswith("]"):
            tag = part[1:-1].strip().lower()
            mood = tag if tag in MOODS else "calm"
        elif re.search(r"\w", part):
            if out and out[-1][0] == mood:
                out[-1] = (mood, out[-1][1] + " " + part.strip())
            else:
                out.append((mood, part.strip()))
    return out


def synthesize(text, path, tries=4):
    for attempt in range(1, tries + 1):         # the service drops a connection now and then
        try:
            return _synthesize(text, path)
        except ImportError:
            raise
        except Exception:
            if attempt == tries:
                raise
            time.sleep(3 * attempt)


def _synthesize(text, path):
    import edge_tts
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:                  # MP3 frames from one voice can simply follow each other
        for mood, line in segments(text):
            speed, pitch, volume = MOODS[mood]
            talk = edge_tts.Communicate(line, VOICE, rate=f"{int(RATE.rstrip('%')) + speed:+d}%",
                                        pitch=f"{int(PITCH.rstrip('Hz')) + pitch:+d}Hz", volume=f"{volume:+d}%")
            for chunk in talk.stream_sync():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
    if tmp.stat().st_size < 1000:
        raise ValueError("empty recording")
    tmp.replace(path)


