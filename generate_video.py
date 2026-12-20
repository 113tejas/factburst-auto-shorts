import asyncio
import os
import json
import subprocess
import urllib.request
import urllib.error
import math
import time
import wave
import array
import re
import io
import html

from urllib.parse import urlencode, quote
from pathlib import Path
from datetime import datetime, timezone, timedelta
from functools import lru_cache

import edge_tts
from PIL import Image, ImageDraw, ImageFont, features, ImageOps

if not features.check("raqm"):
    raise RuntimeError("Install Pillow with RAQM")

BASE = "https://generativelanguage.googleapis.com/v1beta"
KEY = os.environ.get("GEMINI_API_KEY", "").strip()

FONT = "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf"
LATIN_FONT = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
if not Path(LATIN_FONT).is_file():
    LATIN_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

HISTORY = Path("topic_history.json")

history = (
    json.loads(HISTORY.read_text(encoding="utf-8"))
    if HISTORY.exists()
    else ["Great Emu War"]
)

categories = [
    "Nature",
    "Devotion",
    "Science",
    "History",
    "Temples",
    "Animals",
    "Space",
    "Geography",
    "Inventions",
    "General facts",
    "Women’s Health & Awareness"
]

day = datetime.now(
    timezone(timedelta(hours=5, minutes=30))
).date()

category = categories[day.toordinal() % len(categories)]


def api(path, payload=None):
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                BASE + path,
                data=(
                    json.dumps(payload).encode()
                    if payload is not None
                    else None
                ),
                headers={
                    "x-goog-api-key": KEY,
                    "Content-Type": "application/json"
                }
            )

            with urllib.request.urlopen(
                req, timeout=45
            ) as response:
                return json.load(response)

        except urllib.error.HTTPError as e:
            message = e.read().decode(
                "utf-8", errors="replace"
            ).replace(KEY, "[REDACTED]")

            print(
                f"Gemini HTTP {e.code}: {message}",
                flush=True
            )

            if e.code in (500, 502, 503, 504):
                if attempt < 2:
                    time.sleep(3 * (attempt + 1))
                    continue

            raise

        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise

            time.sleep(10 * (attempt + 1))


def content():
    if not KEY:
        raise RuntimeError("GEMINI_API_KEY missing; use FACTBURST_SCRIPT for offline script reuse.")
    prompt = f"""
Create two family-friendly educational videos
for the YouTube channel FactBurst Daily.

Category: {category}
Date: {day}

Avoid previously used topics:
{json.dumps(history, ensure_ascii=False)}

Choose one fresh and specific educational topic
with freely licensed photographs available
on Wikimedia Commons.

LANGUAGE REQUIREMENTS:

- Use natural conversational Telugu-English mix.
- Speak like a friendly Telugu YouTube presenter.
- Use Telugu script for Telugu words.
- Use Latin script for common English words.
- Avoid complicated literary Telugu.
- Avoid robotic or textbook-style narration.
- Do not force English words into every sentence.
- Use simple language understood by adults
  and children.
- First scene must open immediately with a specific surprising fact or question, with no greeting or logo introduction.
- Make the first scene title a short curiosity hook that is understandable without audio.
- Build curiosity with a new detail in each scene; deliver the promised answer before the ending.
- Avoid misleading clickbait, invented facts and exaggerated claims.
- End both videos with a natural invitation to subscribe to FactBurst Daily; use the final scene title "Subscribe to FactBurst Daily".
- For Women’s Health & Awareness, use neutral educational topics, avoid diagnosis, treatment instructions and miracle claims. Prefer established guidance from WHO, NHS, or MedlinePlus. Do not invent citations. Medical scripts require human source verification before publication.

Example narration style:

మీకు తెలుసా? ఈ Mimic Octopus సముద్రంలో
ఉండే ఒక amazing creature. Danger వచ్చినప్పుడు
ఇది ఇతర sea animals లాగా తన రూపాన్ని
మార్చుకోగలదు.

VISUAL REQUIREMENTS:

- Every scene must have a relevant visual.
- The actual subject must appear in the video.
- If the topic is Mimic Octopus, show the
  actual Mimic Octopus.
- If the topic is a particular temple,
  show that exact temple.
- If the topic is an animal, show that animal.
- Do not use generic trees, cartoon people,
  unrelated buildings or random images.
- Provide a precise English image search query
  for every scene.
- Include the exact subject name in each query.
- Choose visually documented subjects.
- Set topic to the short canonical subject name, not a sentence or a description of its behavior.
- Use simple subject names in image queries; avoid requiring rare action photographs.

CONTENT REQUIREMENTS:

- Suitable for a general audience.
- Interesting for adults and children.
- No violence, sexual content, hate or horror.
- No dangerous instructions.
- No advertising.
- Use established facts.
- Do not invent statistics or historical facts.
- Distinguish religious beliefs from history.
- Different openings for Short and Long Video.
- Main title under 75 characters.
- Scene titles under 35 characters.

Return only valid JSON with these fields:

topic: English topic name
title: Telugu-English video title
description: Telugu-English description
short: exactly 4 scene objects
long: exactly 12 scene objects

Every scene must contain:

title: Telugu-English scene title
narration: Telugu-English narration
visual_query: precise English Wikimedia Commons
image search phrase naming the exact subject
and relevant scene detail.

Short narration: 60 to 75 words total.
Long narration: 550 to 650 words total.

No markdown.
"""

    models = []
    token = None

    while True:
        path = "/models?pageSize=100"

        if token:
            path += "&pageToken=" + quote(token, safe="")

        result = api(path)
        models.extend(result.get("models", []))

        token = result.get("nextPageToken")

        if not token:
            break

    names = [
        m["name"]
        for m in models
        if "generateContent" in
        m.get("supportedGenerationMethods", [])
        and "gemini" in m["name"]
        and "flash" in m["name"]
        and not any(
            x in m["name"]
            for x in [
                "image", "audio", "tts",
                "live", "embedding", "robotics"
            ]
        )
    ]

    names = sorted(
        set(names),
        key=lambda n: (
            "preview" in n,
            "experimental" in n,
            "lite" not in n
        )
    )

    if not names:
        raise RuntimeError(
            "No compatible Gemini Flash models available."
        )

    print("Available models:", names, flush=True)

    for model in names[:4]:
        try:
            print("Trying:", model, flush=True)

            response = api(
                "/" + model + ":generateContent",
                {
                    "contents": [
                        {
                            "parts": [
                                {"text": prompt}
                            ]
                        }
                    ],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": 0.7,
                        "maxOutputTokens": 8192
                    }
                }
            )

            raw = "".join(
                p.get("text", "")
                for p in response["candidates"][0]
                ["content"]["parts"]
                if not p.get("thought")
            ).strip()

            raw = re.sub(
                r"^```(?:json)?\s*|\s*```$",
                "",
                raw
            ).strip()

            c = json.loads(raw)

            assert c["topic"].strip()

            assert (
                c["topic"].strip().casefold()
                not in {
                    x.strip().casefold()
                    for x in history
                }
            )

            assert len(c["short"]) == 4
            assert len(c["long"]) == 12
            assert c["title"].strip()
            assert c["description"].strip()

            assert all(
                s["title"].strip()
                and s["narration"].strip()
                and s["visual_query"].strip()
                and re.search(r"[A-Za-z]", s["narration"])
                and re.search(r"[\u0C00-\u0C7F]", s["narration"])
                for s in c["short"] + c["long"]
            )

            assert 40 <= sum(
                len(s["narration"].split())
                for s in c["short"]
            ) <= 105

            assert 400 <= sum(
                len(s["narration"].split())
                for s in c["long"]
            ) <= 800

            assert len(c["title"]) < 90

            assert not any(
                ch in c["title"] + c["description"]
                for ch in "<>"
            )

            print(
                "Content generated:",
                c["topic"],
                flush=True
            )

            return c

        except Exception as e:
            print(
                "Model failed:",
                model,
                type(e).__name__,
                str(e).replace(KEY, "[REDACTED]"),
                flush=True
            )

    raise RuntimeError(
        "All Gemini models failed."
    )


def run(*args):
    subprocess.run(args, check=True)


def duration(p):
    return float(
        subprocess.check_output([
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "csv=p=0",
            p
        ])
    )


def clean(s):
    return html.unescape(
        re.sub(r"<[^>]*>", "", s or "")
    ).strip()


def commons(params):
    url = (
        "https://commons.wikimedia.org/w/api.php?"
        + urlencode(params)
    )

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent":
            "FactBurstDaily/1.0 educational video generator"
        }
    )

    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def normalize(s):
    return re.sub(
        r"[^a-z0-9]+",
        " ",
        s.lower()
    ).strip()


class VisualUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=32)
def find_visual(query, topic):

    print("Searching image:", query, flush=True)

    # Keep the full subject check; use shorter searches to find candidates.
    terms = [query, topic]
    words = query.split()
    if len(words) > 3:
        terms.extend([" ".join(words[:3]), " ".join(words[:2])])
    for term in dict.fromkeys(terms):

        data = commons({
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": term + " filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": 30,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|mime",
            "iiurlwidth": 1280
        })

        pages = sorted(
            data.get("query", {})
            .get("pages", {}).values(),
            key=lambda x: x.get("index", 999)
        )

        for page in pages:
            try:
                info = page["imageinfo"][0]
                meta = info.get("extmetadata", {})

                license_name = clean(
                    meta.get(
                        "LicenseShortName", {}
                    ).get("value", "")
                )

                allowed = [
                    "CC0",
                    "Public domain",
                    "CC BY 4.0",
                    "CC BY 3.0",
                    "CC BY 2.0"
                ]

                if license_name not in allowed:
                    continue

                label = (
                    page["title"] + " " +
                    clean(
                        meta.get(
                            "ImageDescription", {}
                        ).get("value", "")
                    )
                )

                if normalize(topic) not in normalize(label):
                    continue

                image_url = info.get(
                    "thumburl",
                    info["url"]
                )

                req = urllib.request.Request(
                    image_url,
                    headers={
                        "User-Agent":
                        "FactBurstDaily/1.0 educational video generator"
                    }
                )

                with urllib.request.urlopen(
                    req, timeout=60
                ) as r:
                    image_data = r.read(20_000_000)

                im = ImageOps.exif_transpose(
                    Image.open(io.BytesIO(image_data))
                ).convert("RGB")

                if min(im.size) < 200:
                    continue

                credit = {
                    "title": page["title"],
                    "artist": clean(
                        meta.get(
                            "Artist", {}
                        ).get("value", "Unknown")
                    ),
                    "license": license_name,
                    "license_url": meta.get(
                        "LicenseUrl", {}
                    ).get("value", ""),
                    "source": info["descriptionurl"]
                }

                print(
                    "Image selected:",
                    page["title"],
                    flush=True
                )

                return im, credit

            except Exception as e:
                print(
                    "Image skipped:",
                    type(e).__name__,
                    flush=True
                )

    raise VisualUnavailable(
        "No suitable licensed image found for " + query
    )


@lru_cache(maxsize=128)
def caption_font(path, size):
    return ImageFont.truetype(path, size)


def caption_runs(s, size):
    # Keep Telugu syllables together for RAQM shaping.
    for part in re.findall(r"[\\u0C00-\\u0C7F\\u200C\\u200D]+|[^\\u0C00-\\u0C7F\\u200C\\u200D]+", s):
        telugu = bool(re.search(r"[\\u0C00-\\u0C7F]", part))
        yield part, caption_font(FONT if telugu else LATIN_FONT, size), "te" if telugu else "en"


def caption_width(d, s, size):
    return sum(d.textlength(part, font=f, language=lang)
               for part, f, lang in caption_runs(s, size))


def caption_box(d, s, size):
    boxes = [d.textbbox((0, 0), part, font=f, language=lang, anchor="ls")
             for part, f, lang in caption_runs(s, size)]
    return (min((b[1] for b in boxes), default=0),
            max((b[3] for b in boxes), default=0))


def text(d, s, w, y, size, space):
    for z in range(size, 11, -1):
        lines = []
        for word in s.split():
            if lines and caption_width(d, lines[-1] + " " + word, z) <= w - 100:
                lines[-1] += " " + word
            else:
                lines.append(word)
        boxes = [caption_box(d, line, z) for line in lines]
        widths = [caption_width(d, line, z) for line in lines]
        total = sum(bottom - top + 9 for top, bottom in boxes)
        if total <= space and all(width <= w - 80 for width in widths):
            y += (space - total) // 2
            for line, (top, bottom), width in zip(lines, boxes, widths):
                x = (w - width) / 2
                for part, f, lang in caption_runs(line, z):
                    d.text((x, y - top), part, font=f, fill="white",
                           language=lang, anchor="ls")
                    x += d.textlength(part, font=f, language=lang)
                y += bottom - top + 9
            return
    raise ValueError("Caption too long")


def picture(
    w, h, title, caption,
    i, t, photo, credit
):

    im = Image.new(
        "RGB", (w, h), "#10232E"
    )

    d = ImageDraw.Draw(im)

    top = int(h * 0.15)
    bottom = int(h * 0.73)

    area = (
        w - 24,
        bottom - top - 12
    )

    zoom = (
        1 + 0.04 *
        (1 - math.cos(t * 0.35)) / 2
    )

    fitted = ImageOps.contain(
        photo,
        (
            int(area[0] * zoom),
            int(area[1] * zoom)
        )
    )

    layer = Image.new(
        "RGB", area, "#10232E"
    )

    layer.paste(
        fitted,
        (
            (area[0] - fitted.width) // 2,
            (area[1] - fitted.height) // 2
        )
    )

    im.paste(layer, (12, top))

    d.rounded_rectangle(
        (15, 8, w - 15, top - 4),
        radius=15,
        fill="#173D45"
    )

    text(
        d, title, w,
        8, 38, top - 16
    )

    d.rounded_rectangle(
        (
            15,
            bottom,
            w - 15,
            int(h * 0.93)
        ),
        radius=15,
        fill="#173D45"
    )

    text(
        d, caption, w,
        bottom + 8,
        34,
        int(h * 0.20) - 12
    )

    f = caption_font(LATIN_FONT, 15)

    d.text(
        (w // 2, int(h * 0.96)),
        "FACTBURST DAILY | Wikimedia Commons",
        font=f,
        fill="white",
        anchor="mm"
    )

    return im


async def render(
    scenes, output, w, h,
    prefix, topic, credits
):

    files = []

    for i, scene in enumerate(scenes):

        photo, credit = find_visual(
            scene["visual_query"],
            topic
        )

        credits.append(credit)

        audio = f"{prefix}_{i}.mp3"
        video = f"{prefix}_{i}.mp4"

        print(
            f"Rendering {prefix} scene {i + 1}",
            flush=True
        )

        for attempt in range(3):
            try:
                await edge_tts.Communicate(
                    scene["narration"],
                    "te-IN-MohanNeural",
                    rate="-5%"
                ).save(audio)

                break

            except Exception:

                if attempt == 2:
                    raise

                await asyncio.sleep(10)

        audio_secs = duration(audio)
        secs = audio_secs + 0.4

        words = scene["narration"].split()

        chunks = [
            " ".join(words[j:j + 10])
            for j in range(0, len(words), 10)
        ]

        p = subprocess.Popen(
            [
                "ffmpeg",
                "-y",
                "-loglevel", "error",
                "-f", "rawvideo",
                "-pixel_format", "rgb24",
                "-video_size", f"{w}x{h}",
                "-framerate", "12",
                "-i", "-",
                "-i", audio,
                "-af", "apad",
                "-t", str(secs),
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-ar", "44100",
                "-ac", "2",
                video
            ],
            stdin=subprocess.PIPE
        )

        try:

            for n in range(
                math.ceil(secs * 12)
            ):

                chunk = min(
                    len(chunks) - 1,
                    int(
                        n / 12
                        / max(audio_secs, 0.1)
                        * len(words)
                    ) // 10
                )

                if n % 2 == 0:

                    frame = picture(
                        w, h,
                        scene["title"],
                        chunks[chunk],
                        i,
                        n / 12,
                        photo,
                        credit
                    ).tobytes()

                p.stdin.write(frame)

        finally:
            p.stdin.close()
            code = p.wait()

        if code:
            raise RuntimeError(
                "Rendering failed"
            )

        files.append(video)

    listing = f"{prefix}_concat.txt"

    Path(listing).write_text(
        "\n".join(
            f"file '{f}'"
            for f in files
        )
    )

    if not Path("bed.wav").exists():

        samples = array.array("h")

        notes = [
            330, 392, 494, 440,
            392, 294, 330, 262,
            294, 330, 392, 523,
            494, 440, 392, 294
        ]

        for note in notes:

            for n in range(16536):

                t = n / 22048

                samples.append(
                    int(
                        480
                        * math.sin(
                            math.tau * note * t
                        )
                        * math.exp(-5 * t)
                        * math.sin(
                            math.pi * t / 0.75
                        )
                    )
                )

        with wave.open("bed.wav", "wb") as f:

            f.setparams(
                (
                    1, 2, 22048, 0,
                    "NONE", "none"
                )
            )

            f.writeframes(
                samples.tobytes()
            )

    run(
        "ffmpeg",
        "-y",
        "-loglevel", "error",
        "-f", "concat",
        "-safe", "0",
        "-i", listing,
        "-stream_loop", "-1",
        "-i", "bed.wav",
        "-filter_complex",
        "[0:a][1:a]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "0:v",
        "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-movflags", "+faststart",
        output
    )

    print(
        f"Created {output}",
        flush=True
    )


async def main():

    if category == "Women’s Health & Awareness":
        raise RuntimeError("Medical topic requires verified source integration and review before automatic publication.")

    # Validate every visual before spending time rendering either video.
    original_history = history.copy()
    local_script = os.environ.get("FACTBURST_SCRIPT") or ("input_script.json" if Path("input_script.json").exists() else "")
    for attempt in range(3):
        c = json.loads(Path(local_script).read_text(encoding="utf-8")) if local_script else content()
        if len(c["short"]) != 4 or len(c["long"]) != 12 or not c["topic"].strip():
            raise ValueError("Invalid input script")
        if c["topic"].strip().casefold() in {x.strip().casefold() for x in original_history}:
            raise ValueError("Topic already used")
        try:
            for scene in c["short"] + c["long"]:
                find_visual(scene["visual_query"], c["topic"])
            break
        except VisualUnavailable as exc:
            print(f"Topic rejected: {c['topic']}: {exc}", flush=True)
            history.append(c["topic"])
            find_visual.cache_clear()
            if attempt == 2 or local_script:
                raise
    history[:] = original_history
    credits = []
    # Check caption layout before TTS or video encoding.
    for scenes, w, h in [(c["short"], 720, 1280), (c["long"], 1280, 720)]:
        for scene in scenes:
            words = scene["narration"].split()
            for j in range(0, len(words), 10):
                picture(w, h, scene["title"], " ".join(words[j:j+10]), 0, 0, Image.new("RGB", (300, 300)), {})

    await render(
        c["short"],
        "short.mp4",
        720, 1280,
        "short",
        c["topic"],
        credits
    )

    await render(
        c["long"],
        "long.mp4",
        1280, 720,
        "long",
        c["topic"],
        credits
    )

    unique = {
        x["source"]: x
        for x in credits
    }

    attribution = (
        "\n\nVisual credits (animated framing):\n"
        + "\n".join(
            f'{x["title"]} - '
            f'{x["artist"]} - '
            f'{x["license"]} '
            f'{x["license_url"]} '
            f'{x["source"]}'
            for x in unique.values()
        )
    )

    c["description"] += attribution

    if len(
        c["description"].encode("utf-8")
    ) > 4900:

        raise RuntimeError(
            "Image credits exceed YouTube description limit"
        )

    Path("video_metadata.json").write_text(
        json.dumps(
            c,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    HISTORY.write_text(
        json.dumps(
            history + [c["topic"]],
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print(
        "Both videos generated:",
        c["topic"],
        flush=True
    )


if __name__ == "__main__":
    if "--font-test" in __import__("sys").argv:
        picture(720, 1280, "Amazing చేప", "Light refraction వల్ల target వేరే చోట కనిపిస్తుంది", 0, 0, Image.new("RGB", (300, 300)), {}).save("font_test.png")
        print("Font preview saved: font_test.png", flush=True)
    else:
        asyncio.run(main())
     
