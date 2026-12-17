"""Records Gupta ji's voice for each story scene: a normal Hindi male voice through the free edge-tts package.
Optional. If the package is missing or the service is down, the app falls back to the phone's own voice.
Files: data/kahani/audio/<date>/<story>-<scene>.mp3, linked from each scene's "audio" field."""
import os, re, shutil, time
from pathlib import Path
from . import kahani

VOICE = os.getenv("KAHANI_VOICE") or "hi-IN-MadhurNeural"
PITCH = os.getenv("KAHANI_PITCH") or "+0Hz"
RATE = os.getenv("KAHANI_RATE") or "+10%"
TAKE = "v2"                                     # change this to re-record all kept stories in new settings
KEEP_DAYS = 10
# (speed %, pitch Hz, volume %) added to the base voice for each mood
MOODS = {"excited": (8, 6, 10), "fun": (5, 4, 5), "sad": (-6, -3, -10),
         "worried": (-3, -2, -5), "serious": (-3, -2, 5), "calm": (0, 0, 0)}
BUDGET_SECONDS = 240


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


def record(folder):
    folder = Path(folder)
    days = sorted(kahani.load(folder / "index.json", []))
    audio = folder / "audio"
    if audio.exists():
        for old in audio.iterdir():
            if old.is_dir() and old.name not in days[-KEEP_DAYS:]:
                shutil.rmtree(old)
    if not days:
        return "no stories yet"
    start, done, missing, error = time.time(), 0, 0, ""
    for day in reversed(days[-KEEP_DAYS:]):
        stories = kahani.load(folder / f"{day}.json", [])
        for s in stories:
            sid = re.sub(r"[^A-Za-z0-9_-]", "", str(s["id"]))
            for n, c in enumerate(s["scenes"]):
                if day != days[-1] and not c.get("audio"):
                    continue                    # past days are only re-recorded, never newly recorded
                path = audio / day / f"{sid}-{n}-{TAKE}.mp3"
                link = f"kahani/audio/{day}/{path.name}"
                if c.get("audio") == link and path.exists():
                    done += 1
                    continue
                if error.count(";") >= 2 or time.time() - start > BUDGET_SECONDS:
                    missing += 1
                    continue
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    synthesize(c.get("say") or c["text"], path)
                    old, c["audio"] = c.get("audio"), link
                    if old and old != link:
                        (folder.parent / old).unlink(missing_ok=True)
                    done += 1
                except ImportError:
                    return "off (edge-tts not installed)"
                except Exception as e:         # an older recording, if any, stays in use
                    path.with_suffix(".tmp").unlink(missing_ok=True)
                    missing += 1
                    error += f"{type(e).__name__};"
        kahani.save(folder / f"{day}.json", stories)
    return f"{done} scenes recorded" + (f", {missing} waiting {error}" if missing else "")
