import asyncio
import json
import math
import random
import re
import subprocess
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from io import BytesIO

import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps

VOICE = "te-IN-ShrutiNeural"
FPS = 12

IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).date()

HISTORY = Path("topic_history.json")

TELUGU_FONT = (
    "/usr/share/fonts/truetype/noto/"
    "NotoSansTelugu-Regular.ttf"
)

ENGLISH_FONT = (
    "/usr/share/fonts/truetype/dejavu/"
    "DejaVuSans.ttf"
)

def load_history():
    if not HISTORY.exists():
        return []

    data = json.loads(HISTORY.read_text(encoding="utf-8"))

    if not isinstance(data, list):
        raise ValueError("Invalid topic_history.json")

    return data


def choose_topic(history):
    import os
    import urllib.error
    used = {str(x).strip().casefold() for x in history}
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY")
    base = "https://generativelanguage.googleapis.com/v1beta/"
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    models = []
    token = ""
    while True:
        query = urllib.parse.urlencode({"pageSize": 100, **({"pageToken": token} if token else {})})
        with urllib.request.urlopen(urllib.request.Request(base + "models?" + query, headers=headers), timeout=30) as response:
            page = json.load(response)
        models.extend(page.get("models", []))
        token = page.get("nextPageToken")
        if not token:
            break
    names = [m["name"] for m in models if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in m["name"] and "flash" in m["name"] and not any(x in m["name"] for x in ("tts", "image", "audio", "live", "robotics", "preview", "experimental", "exp-"))]
    names.sort(key=lambda n: ("lite" not in n, n), reverse=False)
    if not names:
        raise RuntimeError("No compatible Gemini Flash text model found")
    prompt = (
        "Create a Telugu-English educational YouTube Short for FactBurst Daily. "
        "Choose a fresh visually rich topic from history, animals, space, geography, "
        "technology, inventions, culture or science. Avoid: "
        + json.dumps(history, ensure_ascii=False)
        + "\nReturn JSON: topic, name, hook, facts, visual_topics. "
        "Topic must be an English Wikipedia article title. Name must be short. "
        "Write a compelling natural Telugu hook and exactly three short facts. "
        "Keep total narration under 75 words. Avoid disputed claims and exaggeration. "
        "Use conversational Telugu with natural English, spell years in spoken Telugu. "
        "visual_topics must contain five English Wikimedia Commons image search phrases, "
        "one for the hook, each of the three facts, and the ending. "
        "Choose concrete, directly relevant subjects with available photographs or historical art."
    )

    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7}}
    for model in names[:5]:
        try:
            print("Trying model:", model, flush=True)
            request = urllib.request.Request(base + model + ":generateContent", data=json.dumps(payload).encode(), headers=headers, method="POST")
            with urllib.request.urlopen(request, timeout=90) as response:
                result = json.load(response)
            raw = result["candidates"][0]["content"]["parts"][0]["text"]
            item = json.loads(raw)
            if not all(isinstance(item.get(k), str) and item[k].strip() for k in ("topic", "name", "hook")):
                raise ValueError("Invalid topic fields")
            if item["topic"].strip().casefold() in used:
                raise ValueError("Duplicate topic")
            facts = item.get("facts", [])
            if not isinstance(facts, list) or len(facts) != 3 or not all(isinstance(f, str) and f.strip() for f in facts):
                raise ValueError("Invalid facts")
            queries = item.get("visual_topics", [])
            if not isinstance(queries, list) or len(queries) != 5 or not all(isinstance(q, str) and q.strip() for q in queries):
                raise ValueError("Missing visual queries")
            print("New topic generated successfully", flush=True)
            return item
        except urllib.error.HTTPError as error:
            print("Gemini HTTP error:", error.code, flush=True)
        except Exception as error:
            print("Gemini generation failed:", type(error).__name__, flush=True)
    raise RuntimeError("No Gemini model generated a fresh topic; publishing stopped.")


def get_image(query, used):
    import html
    headers = {"User-Agent": "FactBurstDaily/2.0 (https://github.com/113tejas/factburst-auto-shorts)"}
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query + " filetype:bitmap", "gsrnamespace": 6,
        "gsrlimit": 20, "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": 1000
    })
    try:
        req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + params, headers=headers)
        with urllib.request.urlopen(req, timeout=35) as response:
            pages = json.load(response).get("query", {}).get("pages", {})
        for page in sorted(pages.values(), key=lambda p: p.get("index", 999)):
            if page["pageid"] in used:
                continue
            info = page["imageinfo"][0]
            meta = info.get("extmetadata", {})
            license_name = meta.get("LicenseShortName", {}).get("value", "").lower()
            if license_name not in ("public domain", "cc0", "cc0 1.0", "cc by 4.0", "cc by 3.0", "cc by 2.0"):
                continue
            try:
                req = urllib.request.Request(info.get("thumburl") or info["url"], headers=headers)
                with urllib.request.urlopen(req, timeout=25) as response:
                    photo = Image.open(BytesIO(response.read(15000000))).convert("RGB")
                if min(photo.size) < 300:
                    continue
                used.add(page["pageid"])
                artist = html.unescape(re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Unknown")))
                credit = f"{page['title']} — {artist}; {license_name}; {info['descriptionurl']}"
                if license_name.startswith("cc by "):
                    version = license_name.split()[-1]
                    credit += f"; https://creativecommons.org/licenses/by/{version}/"
                return photo, credit + "; cropped/animated"
            except Exception as error:
                print("Image candidate rejected:", error)
    except Exception as error:
        print("Commons search failed:", error)
    return None, None


def run(*args):
    subprocess.run(args, check=True)


def duration(filename):
    result = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "csv=p=0", filename
    ])

    return float(result.decode().strip())


def font_for(word, size):
    telugu = any(
        "\u0c00" <= ch <= "\u0c7f"
        for ch in word
    )

    path = TELUGU_FONT if telugu else ENGLISH_FONT
    return ImageFont.truetype(path, size)


def draw_text(draw, value, width, top, height, size):
    words = value.split()

    for current_size in range(size, 13, -2):
        lines = []
        line = []
        line_width = 0
        gap = current_size * 0.30

        for word in words:
            font = font_for(word, current_size)
            length = draw.textlength(word, font=font)

            if line and line_width + gap + length > width - 110:
                lines.append(line)
                line = []
                line_width = 0

            line.append((word, font, length))
            line_width += length + gap

        if line:
            lines.append(line)

        spacing = int(current_size * 1.7)

        if len(lines) * spacing > height:
            continue

        if any(
            length > width - 110
            for line in lines
            for _, _, length in line
        ):
            continue

        y = top + (height - len(lines) * spacing) // 2

        for line in lines:
            length = sum(item[2] for item in line)
            length += gap * (len(line) - 1)

            x = (width - length) / 2

            for word, font, word_width in line:
                draw.text(
                    (x, y + spacing * 0.73),
                    word,
                    font=font,
                    anchor="ls",
                    fill="white"
                )

                x += word_width + gap

            y += spacing

        return

    raise ValueError("Text too long")


def frame(item, caption, photo, w, h, t, index):
    # Full-bleed imagery, with photo-derived colors rather than a fixed template.
    from PIL import ImageFilter, ImageEnhance
    zoom = 1.02 + min(t * 0.008, 0.12)
    image = ImageOps.fit(photo, (int(w*zoom), int(h*zoom)))
    x = (image.width-w)//2
    y = (image.height-h)//2
    image = image.crop((x,y,x+w,y+h))
    # Preserve the whole subject over a blurred background.
    background = ImageEnhance.Brightness(image.filter(ImageFilter.GaussianBlur(20))).enhance(0.55)
    foreground = ImageOps.contain(photo, (w, int(h*0.66)))
    background.paste(foreground, ((w-foreground.width)//2, int(h*0.13)+(int(h*0.66)-foreground.height)//2))
    draw = ImageDraw.Draw(background)
    draw_text(draw, item["name"], w, 70, 95, 36)
    draw.rounded_rectangle((28,int(h*.76),w-105,int(h*.88)),radius=24,fill="#161616")
    # Keep captions clear of the Shorts action buttons and bottom controls.
    overlay = Image.new("RGB",(w-133,int(h*.12)),"#161616")
    draw_text(ImageDraw.Draw(overlay),caption,w-133,0,overlay.height,39)
    background.paste(overlay,(28,int(h*.76)))
    draw = ImageDraw.Draw(background)
    draw.text((w//2,40),"FACTBURST DAILY",font=ImageFont.truetype(ENGLISH_FONT,23),fill="#FFE29A",anchor="mm")
    return background


async def create_voice(text, filename):
    text = re.sub(r"(?i)(Voyager|వాయేజర్|వోయేజర్)\s*[-–]?\s*1\b", "వాయేజర్ వన్", text)
    text = re.sub(r"(?<!\d)1977(?!\d)", "పంతొమ్మిది వందల డెబ్బై ఏడు", text)
    text = re.sub(r"(?i)\bNASA\b", "నాసా", text)
    for attempt in range(4):
        try:
            await asyncio.wait_for(
                edge_tts.Communicate(
                    text, VOICE, rate="+5%", pitch="+2Hz"
                ).save(filename),
                timeout=90
            )

            if Path(filename).stat().st_size > 1000:
                return

        except Exception as error:
            print("Voice retry:", type(error).__name__)

        await asyncio.sleep(3 * (attempt + 1))

    raise RuntimeError("Voice generation failed")


async def render(item, scenes, photos, kind, w, h):
    files = []

    for index, narration in enumerate(scenes):
        print(
            f"{kind} scene {index+1}/{len(scenes)}",
            flush=True
        )

        audio = f"{kind}_{index}.mp3"
        video = f"{kind}_{index}.mp4"

        await create_voice(narration, audio)

        voice_seconds = duration(audio)
        seconds = voice_seconds + (0.55 if narration.rstrip().endswith("?") else 0.30)

        words = narration.split()

        captions = [
            " ".join(words[j:j+7])
            for j in range(0, len(words), 7)
        ]

        process = subprocess.Popen([
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo",
            "-pixel_format", "rgb24",
            "-video_size", f"{w}x{h}",
            "-framerate", str(FPS),
            "-i", "-",
            "-i", audio,
            "-af", "apad",
            "-t", str(seconds),
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-ar", "44100",
            "-ac", "2",
            video
        ], stdin=subprocess.PIPE)

        try:
            for n in range(math.ceil(seconds * FPS)):
                t = n / FPS

                part = min(
                    len(captions)-1,
                    int(t / voice_seconds * len(words)) // 7
                )

                if n % 3 == 0:
                    picture = frame(
                        item, captions[part],
                        photos[index], w, h, t, index
                    ).tobytes()

                process.stdin.write(picture)

        finally:
            process.stdin.close()
            result = process.wait()

        if result != 0:
            raise RuntimeError("Video rendering failed")

        files.append(video)

    listing = Path(f"{kind}_list.txt")

    listing.write_text(
        "\n".join(f"file '{f}'" for f in files),
        encoding="utf-8"
    )

    run(
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0",
        "-i", str(listing),
        "-c", "copy",
        "-movflags", "+faststart",
        f"{kind}.mp4"
    )


async def main():
    history = load_history()
    rejected = []
    for attempt in range(3):
        item = choose_topic(history + rejected)
        photos, credits, used = [], [], set()
        for query in item["visual_topics"]:
            photo, credit = get_image(query, used)
            if photo is None:
                break
            photo.thumbnail((1600,1600))
            photos.append(photo)
            credits.append(credit)
        if len(photos) == 5:
            break
        rejected.append(item["topic"])
        print("Rejected topic: insufficient distinct licensed visuals", flush=True)
    else:
        raise RuntimeError("No suitable visual set; refusing to generate a text-only Short.")
    scenes = [item["hook"], *item["facts"], "మరిన్ని ఆసక్తికరమైన విషయాల కోసం FactBurst Daily ని subscribe చేసుకోండి."]
    await render(item, scenes, photos, "short", 720, 1280)
    if duration("short.mp4") > 60:
        raise RuntimeError("Short exceeds 60 seconds")
    metadata = {
        "topic": item["topic"],
        "title": item["hook"][:85],
        "description": item["hook"] + "\n#TeluguFacts #FactBurstDaily #Shorts\n\nImage credits:\n" + "\n".join(credits)
    }
    if len(metadata["description"]) > 5000:
        raise RuntimeError("Image credits exceed YouTube description limit")
    Path("video_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    HISTORY.write_text(json.dumps(history + [item["topic"]], ensure_ascii=False, indent=2), encoding="utf-8")
    print("Short generated successfully!")


if __name__ == "__main__":
    asyncio.run(main())
