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

TOPICS = [
    {
        "topic": "Sunflower",
        "name": "Sunflower",
        "hook": "Sunflower నిజంగా సూర్యుడిని follow అవుతుందా?",
        "facts": [
            "చిన్న sunflower మొక్కలు సూర్యుడి direction వైపు తిరుగుతాయి.",
            "ఈ movement ని heliotropism అంటారు.",
            "ఉదయం తూర్పు వైపు నుంచి వాటి movement మొదలవుతుంది.",
            "సాయంత్రానికి అవి పడమర వైపు తిరుగుతాయి.",
            "రాత్రి సమయంలో తిరిగి తూర్పు వైపు వస్తాయి.",
            "మొక్కలో రెండు వైపులా growth వేర్వేరుగా జరగడం ఇందుకు కారణం.",
            "పెద్దయిన sunflower పువ్వులు సాధారణంగా తూర్పు వైపు ఉంటాయి.",
            "ఉదయం sunlight వల్ల పువ్వులు త్వరగా వెచ్చబడతాయి.",
            "ఈ warmth కొన్ని pollinators ని ఆకర్షించడంలో సహాయపడుతుంది.",
            "మొక్కలకు కూడా internal biological clock ఉంటుంది."
        ]
    },
    {
        "topic": "Moon",
        "name": "Moon",
        "hook": "చందమామ మనతో పాటు ఎందుకు వస్తున్నట్టు కనిపిస్తుంది?",
        "facts": [
            "మనం ప్రయాణిస్తున్నప్పుడు Moon కూడా మనతో వస్తున్నట్టు అనిపిస్తుంది.",
            "దీనికి కారణం చంద్రుడు మనకు చాలా దూరంగా ఉండటమే.",
            "దగ్గరలో ఉన్న చెట్లు వేగంగా వెనక్కి వెళ్తున్నట్టు కనిపిస్తాయి.",
            "దూరంగా ఉన్న వస్తువుల direction చాలా తక్కువగా మారుతుంది.",
            "ఈ visual effect ని motion parallax అంటారు.",
            "చంద్రుడికి సొంతంగా వెలుగు ఉండదు.",
            "సూర్యుడి కాంతిని reflect చేయడం వల్ల మనకు కనిపిస్తాడు.",
            "చంద్రుడి ఆకారం మారుతున్నట్టు కనిపించడాన్ని phases అంటారు.",
            "Moon మీద మన భూమితో పోలిస్తే gravity చాలా తక్కువ.",
            "మనకు కనిపించే చంద్రుడి వైపు దాదాపు ఎప్పుడూ ఒకటే ఉంటుంది."
        ]
    },
    {
        "topic": "Honey bee",
        "name": "Honey Bee",
        "hook": "తేనెటీగలు dance చేసి address చెప్తాయని తెలుసా?",
        "facts": [
            "Honey bees ఆహారం ఎక్కడ ఉందో ఇతర తేనెటీగలకు తెలియజేస్తాయి.",
            "దీనికోసం ప్రత్యేకమైన dance ఉపయోగిస్తాయి.",
            "దాన్ని waggle dance అంటారు.",
            "Dance direction ద్వారా ఆహారం ఉన్న దిశను సూచిస్తాయి.",
            "Dance duration ద్వారా దూరం గురించి సమాచారం ఇస్తాయి.",
            "తేనెటీగలు పూల నుంచి nectar సేకరిస్తాయి.",
            "ఈ సమయంలో pollen ఒక పువ్వు నుంచి మరొక పువ్వుకు చేరుతుంది.",
            "ఈ process ని pollination అంటారు.",
            "చాలా పంటల ఉత్పత్తికి pollination ముఖ్యం.",
            "చిన్న తేనెటీగలు మన ecosystem లో పెద్ద role పోషిస్తాయి."
        ]
    },
    {
        "topic": "Rainbow",
        "name": "Rainbow",
        "hook": "Rainbow చివరికి మనం నిజంగా వెళ్లగలమా?",
        "facts": [
            "Rainbow అనేది ఆకాశంలో ఉన్న solid object కాదు.",
            "Sunlight నీటి బిందువుల్లోకి ప్రవేశించినప్పుడు direction మారుతుంది.",
            "ఈ process ని refraction అంటారు.",
            "కాంతి నీటి బిందువు లోపల reflect అవుతుంది.",
            "బయటకు వచ్చేటప్పుడు వేర్వేరు colours కనిపిస్తాయి.",
            "అన్ని colours కలిసి మనకు rainbow లాగా కనిపిస్తాయి.",
            "Rainbow కనిపించే position మనం ఎక్కడ ఉన్నామనే దానిపై ఆధారపడుతుంది.",
            "మనం ముందుకు వెళ్తే కనిపించే rainbow కూడా మారుతుంది.",
            "కొన్నిసార్లు double rainbow కూడా కనిపిస్తుంది.",
            "సరైన పరిస్థితుల్లో పూర్తి circular rainbow చూడవచ్చు."
        ]
    },
    {
        "topic": "Saturn",
        "name": "Saturn",
        "hook": "ఈ planet చుట్టూ ఉన్న rings దేనితో తయారయ్యాయో తెలుసా?",
        "facts": [
            "Saturn మన solar system లో రెండవ అతిపెద్ద planet.",
            "దాని చుట్టూ అందమైన rings కనిపిస్తాయి.",
            "ఈ rings ఎక్కువగా మంచు ముక్కలతో తయారయ్యాయి.",
            "వాటిలో కొంత rock మరియు dust కూడా ఉంటాయి.",
            "ప్రతి చిన్న particle Saturn చుట్టూ orbit చేస్తుంది.",
            "Saturn ఒక gas giant.",
            "దీనిలో ఎక్కువగా hydrogen మరియు helium ఉంటాయి.",
            "Saturn మీద ఒక రోజు భూమి మీద రోజు కంటే చాలా చిన్నది.",
            "దాని చుట్టూ అనేక moons ఉన్నాయి.",
            "Titan అనే పెద్ద moon కూడా Saturn చుట్టూ తిరుగుతుంది."
        ]
    }
]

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
        "Create a fresh educational topic for FactBurst Daily, "
        "a Telugu science and interesting facts YouTube channel. "
        "Avoid these previously used topics: "
        + json.dumps(history, ensure_ascii=False)
        + "\nReturn only JSON with these fields: "
        "topic, name, hook, facts. "
        "Topic must be an English Wikipedia article title. "
        "Name must be short. "
        "Hook must be a natural, engaging Telugu question. "
        "Facts must contain 12 accurate, distinct sentences "
        "in conversational Telugu mixed with English. "
        "Avoid awkward translations and unverified claims. "
        "Write like a friendly Telugu YouTube storyteller speaking to a friend. "
        "Use short natural spoken sentences, commas for breathing pauses, "
        "and familiar Telugu words. Use English only where it sounds natural. "
        "Connect successive facts naturally without repeating introductions. "
        "Spell numbers and years in spoken Telugu and foreign names phonetically. "
        "For example, వాయేజర్ వన్ and పంతొమ్మిది వందల డెబ్బై ఏడు. Keep topic in English."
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
            if not isinstance(facts, list) or len(facts) < 10 or not all(isinstance(f, str) and f.strip() for f in facts):
                raise ValueError("Invalid facts")
            print("New topic generated successfully", flush=True)
            return item
        except urllib.error.HTTPError as error:
            print("Gemini HTTP error:", error.code, flush=True)
        except Exception as error:
            print("Gemini generation failed:", type(error).__name__, flush=True)
    raise RuntimeError("No Gemini model generated a fresh topic; publishing stopped.")


def get_image(topic):
    try:
        params = urllib.parse.urlencode({
            "action": "query",
            "format": "json",
            "prop": "pageimages",
            "piprop": "original",
            "pilicense": "free",
            "redirects": 1,
            "titles": topic
        })

        url = "https://en.wikipedia.org/w/api.php?" + params

        headers = {
            "User-Agent": (
                "FactBurstDaily/1.0 "
                "(https://github.com/113tejas/factburst-auto-shorts)"
            )
        }

        request = urllib.request.Request(url, headers=headers)

        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.load(response)

        page = next(iter(data["query"]["pages"].values()))
        image_url = page["original"]["source"]

        filename = urllib.parse.unquote(
            image_url.split("/")[-1]
        )

        license_params = urllib.parse.urlencode({
            "action": "query",
            "format": "json",
            "prop": "imageinfo",
            "iiprop": "extmetadata",
            "titles": "File:" + filename
        })

        license_url = (
            "https://commons.wikimedia.org/w/api.php?"
            + license_params
        )

        request = urllib.request.Request(
            license_url, headers=headers
        )

        with urllib.request.urlopen(request, timeout=20) as response:
            license_data = json.load(response)

        info = next(
            iter(license_data["query"]["pages"].values())
        )

        metadata = info["imageinfo"][0]["extmetadata"]

        license_name = metadata.get(
            "LicenseShortName", {}
        ).get("value", "").lower()

        if license_name not in (
            "public domain",
            "cc0",
            "cc0 1.0"
        ):
            return None

        request = urllib.request.Request(
            image_url, headers=headers
        )

        with urllib.request.urlopen(request, timeout=25) as response:
            raw = response.read(15000000)

        return Image.open(BytesIO(raw)).convert("RGB")

    except Exception as error:
        print("Image fallback:", type(error).__name__)
        return None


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


def illustration(draw, topic, x, y, t):
    yellow = "#FFD166"

    if topic == "Sunflower":
        draw.line(
            (x, y, x, y + 145),
            fill="#46A758",
            width=16
        )

        for j in range(14):
            angle = j * math.tau / 14 + math.sin(t) * 0.06
            px = x + 85 * math.cos(angle)
            py = y + 85 * math.sin(angle)

            draw.ellipse(
                (px-28, py-28, px+28, py+28),
                fill=yellow
            )

        draw.ellipse(
            (x-65, y-65, x+65, y+65),
            fill="#7F4F24"
        )

    elif topic == "Rainbow":
        colors = [
            "#EF476F", "#FF8C42", "#FFD166",
            "#06D6A0", "#118AB2", "#735CDD"
        ]

        for i, color in enumerate(colors):
            radius = 205 - i * 24
            draw.arc(
                (x-radius, y-radius+80,
                 x+radius, y+radius+80),
                180, 360, fill=color, width=25
            )

    elif topic == "Honey bee":
        y += int(math.sin(t * 4) * 22)

        for side in (-1, 1):
            draw.ellipse(
                (x + side*50 - 45, y-95,
                 x + side*50 + 45, y),
                fill="#D9F6FF"
            )

        draw.ellipse(
            (x-115, y-60, x+115, y+65),
            fill=yellow
        )

        for j in (-55, -5, 45):
            draw.line(
                (x+j, y-48, x+j, y+52),
                fill="#302B27", width=19
            )

        draw.ellipse(
            (x+80, y-30, x+98, y-12),
            fill="black"
        )

    elif topic == "Saturn":
        draw.ellipse(
            (x-112, y-112, x+112, y+112),
            fill="#E9B872"
        )

        draw.ellipse(
            (x-205, y-42, x+205, y+42),
            outline="#FFE1A8", width=18
        )

    else:
        draw.ellipse(
            (x-125, y-125, x+125, y+125),
            fill="#E2E8F0"
        )

        for dx, dy, r in [
            (-45, -35, 24),
            (35, 50, 30),
            (55, -48, 17)
        ]:
            draw.ellipse(
                (x+dx-r, y+dy-r,
                 x+dx+r, y+dy+r),
                fill="#ADB5BD"
            )


def frame(item, caption, photo, w, h, t, index):
    image = Image.new("RGB", (w, h), "#10243B")
    draw = ImageDraw.Draw(image)

    for j in range(28):
        x = int((j * 137 + t * 12) % w)
        y = int((j * 79) % h)
        draw.ellipse(
            (x-2, y-2, x+2, y+2),
            fill="#40627A"
        )

    draw.rounded_rectangle(
        (24, 25, w-24, int(h*0.19)),
        radius=22,
        fill="#164863"
    )

    draw_text(
        draw,
        item["hook"] if index == 0 else item["name"],
        w, 32, int(h*0.19)-40, 39
    )

    top = int(h * 0.22)
    bottom = int(h * 0.69)

    if photo is not None:
        box_width = w - 80
        box_height = bottom - top

        zoom = 1 + 0.025 * math.sin(t)

        pw = max(box_width, int(box_width * zoom))
        ph = max(box_height, int(box_height * zoom))

        resized = ImageOps.fit(photo, (pw, ph))

        left = (pw - box_width) // 2
        upper = (ph - box_height) // 2

        resized = resized.crop((
            left, upper,
            left + box_width,
            upper + box_height
        ))

        image.paste(resized, (40, top))

    else:
        illustration(
            draw, item["topic"],
            w//2, (top+bottom)//2, t
        )

    draw.rounded_rectangle(
        (25, int(h*0.72), w-25, int(h*0.94)),
        radius=24,
        fill="#164863"
    )

    draw_text(
        draw, caption, w,
        int(h*0.72)+5,
        int(h*0.22)-10, 35
    )

    draw.text(
        (w//2, int(h*0.97)),
        "FACTBURST DAILY",
        font=ImageFont.truetype(ENGLISH_FONT, 20),
        fill="#FFD166",
        anchor="mm"
    )

    return image


async def create_voice(text, filename):
    text = re.sub(r"(?i)(Voyager|వాయేజర్|వోయేజర్)\s*[-–]?\s*1\b", "వాయేజర్ వన్", text)
    text = re.sub(r"(?<!\d)1977(?!\d)", "పంతొమ్మిది వందల డెబ్బై ఏడు", text)
    text = re.sub(r"(?i)\bNASA\b", "నాసా", text)
    for attempt in range(4):
        try:
            await asyncio.wait_for(
                edge_tts.Communicate(
                    text, VOICE, rate="-8%", pitch="+2Hz"
                ).save(filename),
                timeout=90
            )

            if Path(filename).stat().st_size > 1000:
                return

        except Exception as error:
            print("Voice retry:", type(error).__name__)

        await asyncio.sleep(3 * (attempt + 1))

    raise RuntimeError("Voice generation failed")


async def render(item, scenes, photo, kind, w, h):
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
                        photo, w, h, t, index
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
    item = choose_topic(history)

    print("Selected topic:", item["topic"], flush=True)

    photo = get_image(item["topic"])

    if photo is not None:
        photo.thumbnail((1600, 1600))

    subscribe = (
        "ఇలాంటి ఆసక్తికరమైన విషయాలు మరిన్ని తెలుసుకోవాలంటే, "
        "FactBurst Daily ని subscribe చేసుకోండి."
    )

    facts = item["facts"]

    short_scenes = [
        item["hook"],
        facts[0],
        facts[1],
        facts[2],
        subscribe
    ]

    long_scenes = [
        item["hook"],
        "అసలు ఇది ఎందుకు జరుగుతుందో, ఇప్పుడు తెలుసుకుందాం.",
        *facts,
        subscribe
    ]

    await render(
        item, short_scenes, photo,
        "short", 720, 1280
    )

    await render(
        item, long_scenes, photo,
        "long", 1280, 720
    )

    metadata = {
        "topic": item["topic"],
        "title": item["hook"][:85],
        "description": (
            item["hook"]
            + "\n\nLearn something new with FactBurst Daily!"
            + "\n#TeluguFacts #FactBurstDaily #Science"
        )
    }

    Path("video_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    HISTORY.write_text(
        json.dumps(
            history + [item["topic"]],
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("Both videos generated successfully!")


if __name__ == "__main__":
    asyncio.run(main())
