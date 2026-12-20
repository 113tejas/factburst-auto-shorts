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

from pathlib import Path
from datetime import datetime, timezone, timedelta

import edge_tts
from PIL import Image, ImageDraw, ImageFont, features

if not features.check("raqm"):
    raise RuntimeError("Install Pillow with RAQM")

BASE = "https://generativelanguage.googleapis.com/v1beta"
KEY = os.environ["GEMINI_API_KEY"].strip()

FONT = "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf"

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
    "General facts"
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
                req, timeout=180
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

            if e.code in (429, 500, 502, 503, 504):
                if attempt < 2:
                    time.sleep(20 * (attempt + 1))
                    continue

            raise

        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise

            time.sleep(10 * (attempt + 1))


def content():
    prompt = f"""
Create two family-friendly educational Telugu videos
for FactBurst Daily.

Category: {category}
Date: {day}

Avoid previously used topics:
{json.dumps(history, ensure_ascii=False)}

Choose one fresh and specific educational topic.

Requirements:
- Natural Telugu narration.
- Suitable for a general audience.
- Interesting for children and adults.
- No violence, sexual content, hate or horror.
- No dangerous instructions.
- No advertising.
- Use established facts.
- Distinguish religious beliefs from historical facts.
- Spell numbers in Telugu.
- Different openings for Short and Long Video.
- Main title under 75 characters.
- Scene titles under 35 characters.

Return only valid JSON with these fields:

topic: English topic name
title: Telugu video title
description: Telugu description
short: exactly 4 scene objects
long: exactly 12 scene objects

Every scene must contain:
title: Telugu scene title
narration: Telugu narration

Short narration: 60 to 75 words total.
Long narration: 550 to 650 words total.

No markdown.
"""

    models = []
    token = None

    while True:
        path = "/models?pageSize=100"

        if token:
            from urllib.parse import quote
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

    for model in names:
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

            assert all(
                re.search(
                    "[ఀ-౿]", s["narration"]
                )
                for s in c["short"] + c["long"]
            )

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
        "All Gemini models failed. "
        "Check HTTP error details above."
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


def text(d, s, w, y, size, space):
    for z in range(size, 11, -1):
        f = ImageFont.truetype(FONT, z)
        lines = []

        for word in s.split():
            if (
                lines
                and d.textlength(
                    lines[-1] + " " + word,
                    font=f,
                    language="te"
                ) <= w - 120
            ):
                lines[-1] += " " + word
            else:
                lines.append(word)

        boxes = [
            d.textbbox(
                (0, 0),
                line,
                font=f,
                language="te"
            )
            for line in lines
        ]

        total = sum(
            b[3] - b[1] + 9 for b in boxes
        )

        if total <= space and all(
            b[2] - b[0] <= w - 100
            for b in boxes
        ):
            y += (space - total) // 2

            for line, b in zip(lines, boxes):
                d.text(
                    (
                        (w - b[2] - b[0]) // 2,
                        y - b[1]
                    ),
                    line,
                    font=f,
                    fill="white",
                    language="te"
                )

                y += b[3] - b[1] + 9

            return

    raise ValueError("Caption too long")


def picture(w, h, title, caption, i, t):
    im = Image.new(
        "RGB", (w, h), "#DDF3F0"
    )

    d = ImageDraw.Draw(im)

    for k in range(3):
        cx = int(
            (w * k / 3 + t * 20 + i * 130)
            % (w + 140)
        ) - 70

        cy = int(h * .29) + k * 22

        d.ellipse(
            (cx - 75, cy - 18,
             cx + 75, cy + 18),
            fill="#FFFFFF"
        )

    d.ellipse(
        (-100, int(h * .59), w + 100, h),
        fill="#92CFAC"
    )

    d.rounded_rectangle(
        (25, 25, w - 25, int(h * .22)),
        25,
        fill="#173D45"
    )

    text(
        d, title, w, 35,
        38, int(h * .22) - 45
    )

    x = int(w * .28)
    y = int(h * .48) + int(
        6 * math.sin(t * 4)
    )

    s = min(w, h) / 720

    def oval(a, b, c, e, color):
        d.ellipse(
            (
                x + int(a * s),
                y + int(b * s),
                x + int(c * s),
                y + int(e * s)
            ),
            fill=color
        )

    oval(-70, -115, 70, 25, "#E8B78B")
    oval(-72, -125, 72, -65, "#49382E")
    oval(-35, -55, -20, -40, "#17252A")
    oval(20, -55, 35, -40, "#17252A")

    d.arc(
        (x - 25, y - 35, x + 25, y + 5),
        0, 180,
        fill="#673F32",
        width=4
    )

    d.rounded_rectangle(
        (x - 65, y + 25, x + 65, y + 125),
        20,
        fill="#F2A65A"
    )

    d.line(
        [
            (x + 47, y + 47),
            (x + 95, y + 65),
            (
                x + 117 + int(10 * math.sin(6 * t)),
                y + 16
            )
        ],
        fill="#E8B78B",
        width=19
    )

    x = int(w * .73)
    y += int(9 * math.cos(2 * t))

    if category in (
        "Nature", "Animals", "Geography"
    ):
        d.rectangle(
            (x - 15, y, x + 15, y + 100),
            fill="#795548"
        )

        oval(
            -100, -110, 100, 30,
            "#42966A"
        )

    elif category in (
        "Devotion", "History", "Temples"
    ):
        for j in range(4):
            a = 100 - j * 20

            d.rectangle(
                (
                    x - a,
                    y + 70 - j * 40,
                    x + a,
                    y + 105 - j * 40
                ),
                fill="#C99B65"
            )

    else:
        oval(-100, -100, 100, 100, "#4E91D8")
        oval(-75, -60, 10, 5, "#68B984")
        oval(10, 5, 75, 65, "#68B984")

    d.rounded_rectangle(
        (
            25,
            int(h * .72),
            w - 25,
            int(h * .94)
        ),
        25,
        fill="#173D45"
    )

    text(
        d, caption, w,
        int(h * .72) + 10,
        34,
        int(h * .22) - 20
    )

    d.text(
        (w // 2, int(h * .97)),
        "FACTBURST DAILY",
        fill="#173D45",
        anchor="mm"
    )

    for j in range(4):
        a = t + j * math.pi / 2

        u = math.cos(a) * 133
        v = math.sin(a) * 112

        oval(
            u - 7, v - 7,
            u + 7, v + 7,
            "#EDAA36"
        )

    return im


async def render(scenes, output, w, h, prefix):
    files = []

    for i, scene in enumerate(scenes):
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
                        i, n / 12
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
                            math.pi * t / .75
                        )
                    )
                )

        with wave.open("bed.wav", "wb") as f:
            f.setparams(
                (1, 2, 22048, 0, "NONE", "none")
            )

            f.writeframes(samples.tobytes())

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
    c = content()

    await render(
        c["short"],
        "short.mp4",
        720, 1280,
        "short"
    )

    await render(
        c["long"],
        "long.mp4",
        1280, 720,
        "long"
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
    asyncio.run(main())
