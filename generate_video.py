import asyncio
import os
import json
import math
import re
import subprocess
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime, timezone, timedelta
from io import BytesIO
from functools import lru_cache

import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps

VOICE = "te-IN-ShrutiNeural"
FPS = 12
WIDTH = 720
HEIGHT = 1280

IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).date()

HISTORY = Path("topic_history.json")

TELUGU_FONT = (
    "/usr/share/fonts/truetype/noto/"
    "NotoSansTelugu-Bold.ttf"
)

ENGLISH_FONT = (
    "/usr/share/fonts/truetype/dejavu/"
    "DejaVuSans-Bold.ttf"
)

API_KEY = os.getenv("GEMINI_API_KEY", "")

BASE = (
    "https://generativelanguage.googleapis.com/"
    "v1beta/"
)

CATEGORIES = [
    "Indian temples and architecture",
    "Women's hygiene and awareness",
    "Interesting animal facts",
    "Indian Army rescue and humanitarian work",
    "Men's mental wellbeing",
    "Indian mythology and devotion",
    "Everyday technology",
    "Women's mental wellbeing",
    "Nature and wildlife",
    "Interesting Indian history",
    "Human psychology",
    "Science in everyday life",
    "Indian culture and traditions",
    "Space and astronomy"
]

CATEGORY = CATEGORIES[
    TODAY.toordinal() % len(CATEGORIES)
]

PALETTES = [
    ("#351631", "#A63D40"),
    ("#102D27", "#137568"),
    ("#392342", "#94455C"),
    ("#292038", "#A46228"),
    ("#371D31", "#893945"),
    ("#16372B", "#488657"),
    ("#402135", "#B45438")
]


def load_history():
    if not HISTORY.exists():
        return []

    data = json.loads(
        HISTORY.read_text(encoding="utf-8")
    )

    if not isinstance(data, list):
        raise ValueError("Invalid topic history")

    return data


def api(path, payload=None):
    headers = {
        "x-goog-api-key": API_KEY,
        "Content-Type": "application/json"
    }

    body = None

    if payload is not None:
        body = json.dumps(payload).encode()

    request = urllib.request.Request(
        BASE + path,
        data=body,
        headers=headers
    )

    with urllib.request.urlopen(
        request,
        timeout=75
    ) as response:
        return json.load(response)


def available_models():
    models = []
    token = ""

    while True:
        params = {"pageSize": 100}

        if token:
            params["pageToken"] = token

        page = api(
            "models?" +
            urllib.parse.urlencode(params)
        )

        models.extend(page.get("models", []))

        token = page.get("nextPageToken")

        if not token:
            break

    names = [
        model["name"]
        for model in models
        if "generateContent" in
        model.get("supportedGenerationMethods", [])
        and "gemini" in model["name"]
        and "flash" in model["name"]
        and not any(
            word in model["name"]
            for word in [
                "image", "audio", "tts",
                "live", "robotics",
                "experimental"
            ]
        )
    ]

    return sorted(
        names,
        key=lambda n: (
            "preview" in n,
            "lite" not in n,
            n
        )
    )


def gemini(model, prompt):
    result = api(
        model + ":generateContent",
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
                "temperature": 0.7
            }
        }
    )

    parts = result["candidates"][0]["content"]["parts"]

    raw = "".join(
        part.get("text", "")
        for part in parts
        if not part.get("thought")
    )

    return json.loads(raw)


def choose_topic(history):
    previous = {
        str(x).strip().casefold()
        for x in history
    }

    prompt = f"""
Create an original educational YouTube Short
for FactBurst Daily.

Today's category: {CATEGORY}

Avoid these previous topics:
{json.dumps(history, ensure_ascii=False)}

Requirements:

- Select one fresh specific topic.
- Natural conversational Telugu-English mix.
- Friendly Telugu like a real person speaking.
- Strong curiosity hook in the first two seconds.
- Avoid generic introductions.
- Make the opening interesting and surprising.
- Use simple words.
- Suitable for adults and general audiences.
- Explain one clear interesting idea.
- Exactly three short facts.
- Maximum fifty-eight narration words.
- Use spoken Telugu words for numbers and years.
- Never use numerical digits in narration.
- Use reliable established facts.
- Never invent statistics or events.
- Distinguish religious beliefs from history.
- No exaggerated or misleading claims.
- No graphic imagery or violence.
- Army topics should focus on bravery and rescue.
- Health topics should focus on awareness.
- No medical diagnosis or treatment promises.
- Mental health topics must be respectful.
- No sexual content.
- No advertising.
- No repetitive introductions.
- Give five relevant English image search phrases.
- Each visual must match the narration.
- Avoid unrelated moon or space visuals.

Return only JSON in this format:

{{
  "topic": "Specific English topic",
  "name": "Short English or Telugu title",
  "hook": "Interesting Telugu-English question",
  "facts": [
    "First fact",
    "Second fact",
    "Third fact"
  ],
  "visual_topics": [
    "Opening subject",
    "First fact subject",
    "Second fact subject",
    "Third fact subject",
    "Closing subject"
  ]
}}
"""

    for model in available_models()[:4]:
        try:
            print("Trying model:", model, flush=True)

            item = gemini(model, prompt)

            if not all(
                isinstance(item.get(key), str)
                and item[key].strip()
                for key in ["topic", "name", "hook"]
            ):
                continue

            if item["topic"].strip().casefold() in previous:
                continue

            facts = item.get("facts", [])

            if (
                not isinstance(facts, list)
                or len(facts) != 3
                or not all(
                    isinstance(x, str) and x.strip()
                    for x in facts
                )
            ):
                continue

            queries = item.get("visual_topics", [])

            if (
                not isinstance(queries, list)
                or len(queries) != 5
                or not all(
                    isinstance(x, str) and x.strip()
                    for x in queries
                )
            ):
                continue

            speech = " ".join([
                item["hook"],
                *facts
            ])

            if len(speech.split()) > 68:
                continue

            if not re.search(r"[\u0c00-\u0c7f]", speech):
                continue

            if any(c in speech for c in "<>"):
                continue

            item["_model"] = model

            print(
                "New topic generated successfully",
                flush=True
            )

            return item

        except Exception as error:
            print(
                "Content retry:",
                type(error).__name__,
                flush=True
            )

    raise RuntimeError("Content unavailable")


def get_image(query, used):
    import html

    headers = {
        "User-Agent": (
            "FactBurstDaily/4.0 "
            "(https://github.com/113tejas/"
            "factburst-auto-shorts)"
        )
    }

    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": query + " filetype:bitmap",
        "gsrnamespace": 6,
        "gsrlimit": 12,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata",
        "iiurlwidth": 960
    }

    url = (
        "https://commons.wikimedia.org/w/api.php?"
        + urllib.parse.urlencode(params)
    )

    try:
        request = urllib.request.Request(
            url,
            headers=headers
        )

        with urllib.request.urlopen(
            request,
            timeout=12
        ) as response:
            pages = json.load(response).get(
                "query", {}
            ).get("pages", {})

        ordered = sorted(
            pages.values(),
            key=lambda p: p.get("index", 999)
        )

        for page in ordered[:8]:
            if page.get("pageid") in used:
                continue

            info = (
                page.get("imageinfo") or [{}]
            )[0]

            meta = info.get("extmetadata", {})

            license_name = meta.get(
                "LicenseShortName", {}
            ).get("value", "").lower()

            allowed = [
                "public domain",
                "cc0",
                "cc0 1.0",
                "cc by 4.0",
                "cc by 3.0",
                "cc by 2.0"
            ]

            if license_name not in allowed:
                continue

            try:
                image_url = (
                    info.get("thumburl")
                    or info.get("url")
                )

                if not image_url:
                    continue

                request = urllib.request.Request(
                    image_url,
                    headers=headers
                )

                with urllib.request.urlopen(
                    request,
                    timeout=10
                ) as response:
                    photo = Image.open(
                        BytesIO(response.read(15000000))
                    ).convert("RGB")

                if min(photo.size) < 250:
                    continue

                artist = html.unescape(
                    re.sub(
                        r"<[^>]+>",
                        "",
                        meta.get(
                            "Artist", {}
                        ).get("value", "Unknown")
                    )
                )

                if (
                    license_name.startswith("cc by")
                    and artist.strip() in ["", "Unknown"]
                ):
                    continue

                credit = (
                    f"{page['title']} — {artist}, "
                    f"{license_name}, "
                    f"{info['descriptionurl']}"
                )

                if license_name.startswith("cc by"):
                    version = license_name.split()[-1]

                    credit += (
                        " https://creativecommons.org/"
                        f"licenses/by/{version}/"
                    )

                credit += " Cropped and animated."

                if len(credit.encode()) > 800:
                    continue

                used.add(page["pageid"])

                photo.thumbnail((1400, 1400))

                return photo, credit

            except Exception as error:
                if getattr(error, "code", None) in (
                    403, 429
                ):
                    get_image.blocked = True
                    break

                continue

    except Exception as error:
        print(
            "Image search unavailable:",
            type(error).__name__,
            flush=True
        )

        get_image.blocked = True

    return None, None


def create_illustrations(item):
    prompt = f"""
Create four different flat vector illustrations
for an educational animated YouTube Short.

Topic: {item["topic"]}
Opening: {item["hook"]}
Facts: {json.dumps(item["facts"], ensure_ascii=False)}

Draw the actual topic and matching objects.
Each scene should look different.

Use colorful recognizable illustrations.
Use no text.
No violence, nudity or graphic imagery.
For health topics use respectful symbolic visuals.

Each scene contains eight to sixteen shapes.
Artboard coordinates are between zero and one hundred.

Allowed shape formats:

["ellipse","#ffcc44",10,20,90,80]
["rect","#228844",5,5,95,12]
["poly","#ff8855",20,20,80,50,20,80]

Return only valid JSON:

{{
  "drawings": [
    [],
    [],
    [],
    []
  ]
}}
"""

    result = gemini(item["_model"], prompt)

    drawings = result["drawings"]

    if len(drawings) != 4:
        raise ValueError("Incomplete illustrations")

    for scene in drawings:
        if not 4 <= len(scene) <= 32:
            raise ValueError("Invalid illustration")

        for shape in scene:
            kind, color, *points = shape

            if not re.fullmatch(
                r"#[0-9a-fA-F]{6}",
                color
            ):
                raise ValueError("Invalid color")

            valid = (
                kind in ["ellipse", "rect"]
                and len(points) == 4
            ) or (
                kind == "poly"
                and 6 <= len(points) <= 60
                and len(points) % 2 == 0
            )

            if not valid:
                raise ValueError("Invalid shape")

            if not all(
                isinstance(p, (int, float))
                and 0 <= p <= 100
                for p in points
            ):
                raise ValueError("Invalid coordinates")

    return drawings


def painted(shapes, t):
    image = Image.new("RGBA", (640, 640))

    draw = ImageDraw.Draw(image)

    for i, shape in enumerate(shapes):
        kind, color, *coords = shape

        offset = (
            9 * math.sin(t * 4)
            if i >= len(shapes) - 2
            else 0
        )

        points = [
            (
                round(20 + x * 6),
                round(20 + y * 6 + offset)
            )
            for x, y in zip(
                coords[::2],
                coords[1::2]
            )
        ]

        if kind == "poly":
            draw.polygon(points, fill=color)

        else:
            (a, b), (c, d) = points

            box = (
                min(a, c),
                min(b, d),
                max(a, c),
                max(b, d)
            )

            if kind == "ellipse":
                draw.ellipse(box, fill=color)

            else:
                draw.rectangle(box, fill=color)

    return image


def collect_visuals(item):
    photos = []
    credits = []
    used = set()

    sensitive = any(
        word in CATEGORY.lower()
        for word in [
            "hygiene",
            "mental",
            "health"
        ]
    )

    if not sensitive:
        queries = list(dict.fromkeys([
            item["topic"],
            *item["visual_topics"]
        ]))

        for query in queries:
            try:
                photo, credit = get_image(
                    query,
                    used
                )

                if photo is not None:
                    photos.append(photo)
                    credits.append(credit)

            except Exception:
                pass

            if len(photos) >= 4:
                break

            if getattr(get_image, "blocked", False):
                break

    if len(photos) < 4:
        try:
            print(
                "Creating animated illustrations",
                flush=True
            )

            drawings = create_illustrations(item)

            photos.extend(
                drawings[len(photos):]
            )

        except Exception as error:
            print(
                "Illustration retry unavailable:",
                type(error).__name__,
                flush=True
            )

    if not photos:
        return None

    visuals = [
        photos[i % len(photos)]
        for i in range(5)
    ]

    return visuals, credits


BACKUPS = [
    {
        "topic": "Pendulum length",
        "name": "Pendulum",
        "hook": "రెండు ఉయ్యాలల్లో ఏది వేగంగా ఊగుతుంది?",
        "facts": [
            "రెండింటినీ ఒకే చిన్న angle నుంచి వదిలామని ఊహించండి.",
            "చిన్న తాడున్న ఉయ్యాల ముందే ఒక round పూర్తి చేస్తుంది.",
            "తాడు పొడవు నాలుగు రెట్లయితే, ఒక round కి దాదాపు రెట్టింపు time పడుతుంది."
        ]
    },
    {
        "topic": "Solar eclipse alignment",
        "name": "Solar Eclipse",
        "hook": "చిన్న Moon అంత పెద్ద Sun ని ఎలా కప్పేస్తుంది?",
        "facts": [
            "సూర్యుడు చాలా పెద్దవాడు. కానీ మనకి చాలా దూరంలో ఉన్నాడు.",
            "చంద్రుడు దగ్గరగా ఉండటంతో రెండూ ఆకాశంలో దాదాపు ఒకే size లో కనిపిస్తాయి.",
            "చంద్రుడు మధ్యలోకి వచ్చి సూర్యుడిని కప్పినప్పుడు solar eclipse కనిపిస్తుంది."
        ]
    },
    {
        "topic": "Binary counting",
        "name": "Binary",
        "hook": "మూడు లైట్లతో ఎనిమిది numbers చూపించగలమా?",
        "facts": [
            "కుడి నుంచి ఒక్కో light విలువ ఒకటి, రెండు, నాలుగు అనుకుందాం.",
            "మొదటి లైట్, చివరి లైట్ వెలిగితే నాలుగు ప్లస్ ఒకటి, అంటే ఐదు.",
            "అన్నీ ఆఫ్ అయితే సున్నా. అన్నీ ఆన్ అయితే ఏడు. మొత్తం ఎనిమిది combinations."
        ]
    },
    {
        "topic": "Sound vibration",
        "name": "Sound Waves",
        "hook": "స్పీకర్ లో పాట వస్తే గాలి ఏం చేస్తుంది?",
        "facts": [
            "స్పీకర్ ముందు భాగం ముందుకీ వెనక్కీ వేగంగా కదులుతుంది.",
            "దగ్గర్లో గాలి కణాలు ఒకదానికొకటి దగ్గరవుతూ మళ్ళీ దూరమవుతాయి.",
            "ఈ pressure మార్పులు wave లా మన చెవి వరకు ప్రయాణిస్తాయి. అదే sound."
        ]
    }
]


def backup_topic(history):
    previous = {
        str(x).casefold().strip()
        for x in history
    }

    for j in range(len(BACKUPS)):
        index = (
            TODAY.toordinal() + j
        ) % len(BACKUPS)

        item = BACKUPS[index]

        if item["topic"].casefold() not in previous:
            return item, [index] * 5, []

    raise RuntimeError(
        "Online services unavailable and all "
        "backup topics have already been published."
    )


def diagram(kind, t, index):
    image = Image.new("RGBA", (640, 640))
    draw = ImageDraw.Draw(image)

    gold = "#FFDA75"
    coral = "#FF795D"
    mint = "#73E6C4"

    def disk(x, y, radius, color):
        draw.ellipse(
            (
                x-radius,
                y-radius,
                x+radius,
                y+radius
            ),
            fill=color
        )

    def label(x, y, value, size=40):
        draw.text(
            (x, y),
            value,
            fill="white",
            anchor="mm",
            font=ImageFont.truetype(
                ENGLISH_FONT,
                size
            )
        )

    if kind == 0:
        draw.rounded_rectangle(
            (45, 65, 595, 82),
            8,
            fill=gold
        )

        for x, length, color in [
            (160, 105, mint),
            (465, 420, coral)
        ]:
            speed = 2 if length == 105 else 1

            angle = 0.28 * math.cos(
                t * math.pi * speed
            )

            u = x + length * math.sin(angle)
            v = 80 + length * math.cos(angle)

            draw.line(
                (x, 80, u, v),
                fill="white",
                width=5
            )

            disk(x, 80, 9, gold)
            disk(u, v, 34, color)

            label(
                x,
                580,
                "1x" if length == 105 else "4x"
            )

    elif kind == 1:
        x = 320 + 290 * math.cos(
            t * 1.2 + index
        )

        for n in range(24):
            angle = math.pi * n / 12 + t * 0.16

            draw.line(
                [
                    (
                        320 + r * math.cos(angle),
                        320 + r * math.sin(angle)
                    )
                    for r in [
                        205,
                        232 + 12 * math.sin(t * 4)
                    ]
                ],
                fill=gold,
                width=6
            )

        disk(320, 320, 185, gold)
        disk(320, 320, 166, "#FF9D37")
        disk(x, 320, 183, "#241939")

    elif kind == 2:
        value = int(t * 1.6) % 8

        if index == 2:
            value = 5

        if index == 3:
            value = 0 if t < 2 else 7

        for j, bit in enumerate([4, 2, 1]):
            x = 130 + j * 190

            label(x, 145, str(bit))

            disk(x, 305, 80, "#554058")

            disk(
                x,
                305,
                68,
                gold if bit & value else "#231B32"
            )

            label(
                x,
                445,
                str(int(bool(bit & value)))
            )

        label(320, 560, "= " + str(value), 64)

    else:
        draw.polygon(
            [
                (25, 265),
                (80, 265),
                (147, 195),
                (147, 445),
                (80, 375),
                (25, 375)
            ],
            fill=coral
        )

        u = 165 + 10 * math.sin(7 * t)

        draw.line(
            (u, 190, u, 450),
            fill=gold,
            width=9
        )

        for j in range(22):
            x = (
                206 + 18 * j
                + 12 * math.sin(t * 7 - j * 0.56)
            )

            for y in range(230, 430, 30):
                disk(x, y, 5, mint)

    return image


@lru_cache(maxsize=128)
def get_font(telugu, size):
    path = TELUGU_FONT if telugu else ENGLISH_FONT

    return ImageFont.truetype(path, size)


def font_for(word, size):
    telugu = any(
        "\u0c00" <= character <= "\u0c7f"
        for character in word
    )

    return get_font(telugu, size)


def draw_text(draw, text, width, height, size):
    words = text.split()

    for current_size in range(size, 11, -2):
        lines = []
        line = []
        line_width = 0

        gap = current_size * 0.28

        for word in words:
            font = font_for(word, current_size)

            length = draw.textlength(
                word,
                font=font
            )

            if (
                line
                and line_width + length + gap
                > width - 45
            ):
                lines.append(line)
                line = []
                line_width = 0

            line.append((word, font, length))

            line_width += length + gap

        if line:
            lines.append(line)

        spacing = int(current_size * 1.65)

        if len(lines) * spacing > height:
            continue

        if any(
            length > width - 40
            for line in lines
            for word, font, length in line
        ):
            continue

        y = (height - len(lines) * spacing) // 2

        for line in lines:
            length = sum(x[2] for x in line)

            length += gap * (len(line) - 1)

            x = (width - length) / 2

            for word, font, word_width in line:
                draw.text(
                    (x, y + spacing * 0.73),
                    word,
                    font=font,
                    fill="white",
                    anchor="ls"
                )

                x += word_width + gap

            y += spacing

        return


@lru_cache(maxsize=64)
def text_card(text, width, height, size):
    image = Image.new(
        "RGBA",
        (width, height)
    )

    draw_text(
        ImageDraw.Draw(image),
        text,
        width,
        height,
        size
    )

    return image


@lru_cache(maxsize=12)
def backdrop(index):
    color1, color2 = PALETTES[
        (TODAY.toordinal() + index)
        % len(PALETTES)
    ]

    image = Image.new("RGB", (1, 2))

    image.putpixel(
        (0, 0),
        tuple(bytes.fromhex(color1[1:]))
    )

    image.putpixel(
        (0, 1),
        tuple(bytes.fromhex(color2[1:]))
    )

    return image.resize(
        (WIDTH, HEIGHT)
    )


def frame(item, caption, visual, t, index):
    background = backdrop(index).copy()

    draw = ImageDraw.Draw(background)

    for j in range(3):
        radius = (
            235 + 47 * j
            + int(14 * math.sin(t * 2 + j))
        )

        draw.ellipse(
            (
                360-radius,
                555-radius,
                360+radius,
                555+radius
            ),
            outline="#BC916F",
            width=2
        )

    if isinstance(visual, Image.Image):
        art = visual

    elif isinstance(visual, int):
        art = diagram(visual, t, index)

    else:
        art = painted(visual, t)

    scale = (
        1
        + 0.075 * math.sin(1.7 * t + index)
        + 0.045 * (int(t / 2) % 2)
    )

    picture = ImageOps.contain(
        art,
        (
            int(666 * scale),
            int(660 * scale)
        ),
        Image.Resampling.BILINEAR
    )

    position = (
        (WIDTH - picture.width) // 2
        + int(13 * math.sin(t * 1.9)),
        555 - picture.height // 2
        + int(11 * math.cos(2 * t))
    )

    background.paste(
        picture,
        position,
        picture if picture.mode == "RGBA" else None
    )

    draw = ImageDraw.Draw(background)

    draw.text(
        (360, 64),
        "FACTBURST DAILY",
        font=get_font(False, 25),
        fill="#FFE197",
        anchor="mm"
    )

    for j in range(5):
        draw.rounded_rectangle(
            (
                75 + j * 115,
                90,
                181 + j * 115,
                96
            ),
            3,
            fill=(
                "#FFDB7C"
                if j <= index
                else "#806A70"
            )
        )

    draw.rounded_rectangle(
        (28, 912, 628, 1110),
        28,
        fill="#191525"
    )

    title = text_card(
        item["name"],
        720,
        100,
        40
    )

    subtitles = text_card(
        caption,
        600,
        190,
        45
    )

    background.paste(
        title,
        (0, 100),
        title
    )

    background.paste(
        subtitles,
        (28, 916),
        subtitles
    )

    return background


async def create_voice(text, filename):
    text = re.sub(
        r"(?i)(Voyager|వాయేజర్|వోయేజర్)\s*1\b",
        "వాయేజర్ వన్",
        text
    )

    text = text.replace(
        "1977",
        "పంతొమ్మిది వందల డెబ్బై ఏడు"
    )

    text = re.sub(
        r"(?i)\bNASA\b",
        "నాసా",
        text
    )

    for attempt in range(4):
        try:
            await asyncio.wait_for(
                edge_tts.Communicate(
                    text,
                    VOICE,
                    rate="+4%",
                    pitch="+2Hz"
                ).save(filename),
                timeout=90
            )

            if Path(filename).stat().st_size > 1000:
                return

        except Exception as error:
            print(
                "Voice retry:",
                type(error).__name__,
                flush=True
            )

        await asyncio.sleep(3 * (attempt + 1))

    raise RuntimeError("Voice generation failed")


def duration(filename):
    result = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        filename
    ])

    return float(result.decode().strip())


def run(*args):
    subprocess.run(args, check=True)


async def render(item, scenes, visuals):
    files = []

    for index, narration in enumerate(scenes):
        print(
            f"Rendering scene {index+1}/{len(scenes)}",
            flush=True
        )

        audio = f"scene_{index}.mp3"
        video = f"scene_{index}.mp4"

        await create_voice(narration, audio)

        voice_seconds = duration(audio)

        seconds = voice_seconds + (
            0.45 if narration.endswith("?")
            else 0.25
        )

        words = narration.split()

        captions = [
            " ".join(words[j:j+5])
            for j in range(0, len(words), 5)
        ]

        process = subprocess.Popen([
            "ffmpeg",
            "-y",
            "-loglevel", "error",
            "-f", "rawvideo",
            "-pixel_format", "rgb24",
            "-video_size", "720x1280",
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
                    len(captions) - 1,
                    int(
                        t / voice_seconds
                        * len(words)
                    ) // 5
                )

                picture = frame(
                    item,
                    captions[part],
                    visuals[index],
                    t,
                    index
                )

                process.stdin.write(
                    picture.tobytes()
                )

        finally:
            process.stdin.close()
            result = process.wait()

        if result != 0:
            raise RuntimeError("Rendering failed")

        files.append(video)

    listing = Path("short_list.txt")

    listing.write_text(
        "\n".join(
            f"file '{filename}'"
            for filename in files
        ),
        encoding="utf-8"
    )

    run(
        "ffmpeg",
        "-y",
        "-loglevel", "error",
        "-f", "concat",
        "-safe", "0",
        "-i", str(listing),
        "-c", "copy",
        "-movflags", "+faststart",
        "short.mp4"
    )

    seconds = duration("short.mp4")

    if seconds > 59:
        ratio = seconds / 58

        if ratio > 1.35:
            raise RuntimeError(
                "Narration too long for clear speech"
            )

        run(
            "ffmpeg",
            "-y",
            "-loglevel", "error",
            "-i", "short.mp4",
            "-vf", f"setpts=PTS/{ratio}",
            "-af", f"atempo={ratio}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-c:a", "aac",
            "scaled.mp4"
        )

        Path("scaled.mp4").replace("short.mp4")


async def main():
    history = load_history()

    print("Today's category:", CATEGORY, flush=True)

    try:
        item = choose_topic(history)

        result = collect_visuals(item)

    except Exception as error:
        print(
            "Online content unavailable:",
            type(error).__name__,
            flush=True
        )

        result = None

    if result is None:
        print(
            "Using original animated backup",
            flush=True
        )

        item, visuals, credits = backup_topic(history)

    else:
        visuals, credits = result

    print(
        "Selected topic:",
        item["topic"],
        flush=True
    )

    scenes = [
        item["hook"],
        *item["facts"],
        "నచ్చితే FactBurst Daily ని subscribe చేసుకోండి."
    ]

    await render(
        item,
        scenes,
        visuals
    )

    description = (
        item["hook"]
        + "\n\n"
        + "#TeluguFacts #FactBurstDaily #Shorts"
    )

    if credits:
        description += (
            "\n\nImage credits:\n"
            + "\n".join(credits)
        )

    description = description.replace(
        "<", "("
    ).replace(
        ">", ")"
    )

    if len(description.encode()) > 5000:
        raise RuntimeError(
            "Image credits exceed description limit"
        )

    metadata = {
        "topic": item["topic"],
        "title": item["hook"][:85],
        "description": description
    }

    Path("video_metadata.json").write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2
        ),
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

    print(
        "Short generated successfully!",
        flush=True
    )


if __name__ == "__main__":
    asyncio.run(main())
