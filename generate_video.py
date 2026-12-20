import asyncio
import json
import io
import re
import html
import subprocess
import urllib.request
from pathlib import Path
from urllib.parse import urlencode
from functools import lru_cache

import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps, features

VOICE = "te-IN-MohanNeural"
HISTORY = Path("topic_history.json")

TELUGU = "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf"
ENGLISH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def get_script():
    paths = [Path("input_script.json")]
    paths += sorted(Path("backup_scripts").glob("*.json"))

    for path in paths:
        if not path.exists():
            continue

        data = json.loads(path.read_text(encoding="utf-8-sig"))

        for key in ["topic", "title", "description", "short", "long"]:
            if key not in data:
                raise ValueError(f"Missing field: {key}")

        for scene in data["short"] + data["long"]:
            for key in ["title", "narration", "visual_query"]:
                if not scene.get(key):
                    raise ValueError(f"Missing scene field: {key}")

        print("Using local script:", path, flush=True)
        return data

    raise RuntimeError("No input_script.json or backup scripts found.")


def download(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "FactBurstDaily/1.0 EducationalVideo"
        }
    )

    with urllib.request.urlopen(req, timeout=45) as response:
        return response.read()


def clean(value):
    return html.unescape(
        re.sub(r"<[^>]*>", "", value or "")
    ).strip()


@lru_cache(maxsize=32)
def find_image(query, topic):
    allowed = {
        "CC0",
        "Public domain",
        "CC BY 4.0",
        "CC BY 3.0",
        "CC BY 2.0"
    }

    for term in dict.fromkeys([query, topic]):
        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": term + " filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": 20,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": 1280
        }

        url = (
            "https://commons.wikimedia.org/w/api.php?"
            + urlencode(params)
        )

        try:
            data = json.loads(download(url))
        except Exception as error:
            print("Image search failed:", error)
            continue

        pages = data.get("query", {}).get("pages", {})

        for page in pages.values():
            try:
                info = page["imageinfo"][0]
                meta = info.get("extmetadata", {})

                license_name = clean(
                    meta.get("LicenseShortName", {}).get("value")
                )

                if license_name not in allowed:
                    continue

                label = page["title"] + " " + clean(
                    meta.get("ImageDescription", {}).get("value")
                )

                if topic.casefold() not in label.casefold():
                    continue

                photo = Image.open(
                    io.BytesIO(
                        download(info.get("thumburl") or info["url"])
                    )
                )

                photo = ImageOps.exif_transpose(photo).convert("RGB")

                artist = clean(
                    meta.get("Artist", {}).get("value")
                )

                if license_name.startswith("CC BY") and not artist:
                    continue

                credit = (
                    page["title"] + " | "
                    + (artist or "Unknown") + " | "
                    + license_name + " | "
                    + meta.get("LicenseUrl", {}).get("value", "")
                    + " | " + info["descriptionurl"]
                )

                return photo, credit

            except Exception:
                continue

    raise RuntimeError("No suitable licensed image: " + query)


@lru_cache(maxsize=128)
def font(path, size):
    return ImageFont.truetype(path, size)


def runs(text, size):
    parts = re.findall(
        r"[\u0C00-\u0C7F\u200C\u200D]+|"
        r"[^\u0C00-\u0C7F\u200C\u200D]+",
        text
    )

    for part in parts:
        telugu = bool(re.search(r"[\u0C00-\u0C7F]", part))
        yield part, font(TELUGU if telugu else ENGLISH, size)


def width(draw, text, size):
    return sum(
        draw.textlength(part, font=f)
        for part, f in runs(text, size)
    )


def draw_text(draw, text, w, y, height, size):
    for size in range(size, 11, -1):
        lines = []

        for word in text.split():
            if lines and width(
                draw, lines[-1] + " " + word, size
            ) <= w - 80:
                lines[-1] += " " + word
            else:
                lines.append(word)

        line_height = int(size * 1.65)

        if len(lines) * line_height > height:
            continue

        if any(width(draw, line, size) > w - 60 for line in lines):
            continue

        y += (height - len(lines) * line_height) // 2

        for line in lines:
            x = (w - width(draw, line, size)) / 2

            for part, f in runs(line, size):
                draw.text(
                    (x, y + size),
                    part,
                    font=f,
                    fill="white",
                    anchor="ls"
                )
                x += draw.textlength(part, font=f)

            y += line_height

        return

    raise ValueError("Caption too long")


def frame(w, h, title, caption, photo):
    image = Image.new("RGB", (w, h), "#10232E")
    draw = ImageDraw.Draw(image)

    top = int(h * 0.15)
    bottom = int(h * 0.73)

    fitted = ImageOps.contain(
        photo,
        (w - 30, bottom - top - 20)
    )

    image.paste(
        fitted,
        (
            (w - fitted.width) // 2,
            top + (bottom - top - fitted.height) // 2
        )
    )

    draw.rounded_rectangle(
        (15, 8, w - 15, top - 4),
        radius=15,
        fill="#173D45"
    )

    draw_text(draw, title, w, 8, top - 16, 38)

    draw.rounded_rectangle(
        (15, bottom, w - 15, int(h * 0.93)),
        radius=15,
        fill="#173D45"
    )

    draw_text(
        draw,
        caption,
        w,
        bottom + 8,
        int(h * 0.20) - 16,
        34
    )

    draw.text(
        (w // 2, int(h * 0.96)),
        "FACTBURST DAILY",
        font=font(ENGLISH, 18),
        fill="white",
        anchor="mm"
    )

    return image


def run(*args):
    subprocess.run(args, check=True)


def duration(path):
    return float(
        subprocess.check_output([
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "csv=p=0",
            str(path)
        ])
    )


async def make_voice(text, output):
    for attempt in range(3):
        try:
            await edge_tts.Communicate(
                text,
                VOICE,
                rate="-5%"
            ).save(str(output))

            if Path(output).stat().st_size == 0:
                raise RuntimeError("Empty audio")

            return

        except Exception:
            if attempt == 2:
                raise

            await asyncio.sleep(5)


async def render(scenes, output, w, h, prefix, topic, credits):
    folder = Path(prefix + "_work")
    folder.mkdir(exist_ok=True)

    videos = []

    for i, scene in enumerate(scenes):
        print(
            f"Rendering {prefix} scene {i + 1}",
            flush=True
        )

        photo, credit = find_image(
            scene["visual_query"],
            topic
        )

        credits.add(credit)

        audio = folder / f"scene_{i}.mp3"

        await make_voice(scene["narration"], audio)

        seconds = duration(audio)
        words = scene["narration"].split()

        chunks = [
            words[j:j + 8]
            for j in range(0, len(words), 8)
        ]

        listing = folder / f"frames_{i}.txt"
        entries = []

        for j, chunk in enumerate(chunks):
            name = f"frame_{i}_{j}.png"

            frame(
                w,
                h,
                scene["title"],
                " ".join(chunk),
                photo
            ).save(folder / name)

            length = seconds * len(chunk) / len(words)

            entries.append(f"file '{name}'")
            entries.append(f"duration {length:.6f}")

        entries.append(f"file '{name}'")

        listing.write_text(
            "\n".join(entries),
            encoding="utf-8"
        )

        video = folder / f"scene_{i}.mp4"

        run(
            "ffmpeg",
            "-y",
            "-loglevel", "error",
            "-f", "concat",
            "-safe", "0",
            "-i", str(listing),
            "-i", str(audio),
            "-vf", "fps=24",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-ar", "44100",
            "-ac", "2",
            "-t", str(seconds),
            str(video)
        )

        videos.append(video.name)

    concat = folder / "videos.txt"

    concat.write_text(
        "\n".join(f"file '{v}'" for v in videos),
        encoding="utf-8"
    )

    run(
        "ffmpeg",
        "-y",
        "-loglevel", "error",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat),
        "-c", "copy",
        "-movflags", "+faststart",
        output
    )

    print("Created:", output, flush=True)


def font_test():
    if not features.check("raqm"):
        raise RuntimeError("Pillow RAQM support missing")

    photo = Image.new("RGB", (400, 400), "#173D45")

    for w, h, name in [
        (720, 1280, "font_test_short.png"),
        (1280, 720, "font_test_long.png")
    ]:
        frame(
            w,
            h,
            "Amazing చేప",
            "Light refraction వల్ల target వేరే చోట కనిపిస్తుంది",
            photo
        ).save(name)

    print("Font test passed", flush=True)


async def main():
    font_test()

    data = get_script()
    credits = set()

    await render(
        data["short"],
        "short.mp4",
        720,
        1280,
        "short",
        data["topic"],
        credits
    )

    await render(
        data["long"],
        "long.mp4",
        1280,
        720,
        "long",
        data["topic"],
        credits
    )

    description = data["description"].split(
        "\n\nVisual credits:", 1
    )[0]

    data["description"] = (
        description
        + "\n\nVisual credits:\n"
        + "\n".join(sorted(credits))
    )

    if len(data["description"].encode("utf-8")) > 4900:
        raise RuntimeError("Description exceeds YouTube limit")

    Path("video_metadata.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("Both videos generated successfully", flush=True)


if __name__ == "__main__":
    import sys

    if "--font-test" in sys.argv:
        font_test()
    else:
        asyncio.run(main())
