import subprocess
import asyncio
import edge_tts
from pathlib import Path

VOICE = "te-IN-MohanNeural"

story = [
    ("1932 - ఆస్ట్రేలియా",
     "1932లో ఆస్ట్రేలియాలో ఒక విచిత్రమైన సమస్య ఎదురైంది."),
    ("రైతుల సమస్య",
     "వేలాది ఈము పక్షులు రైతుల పంటలను తినేస్తున్నాయి."),
    ("విచిత్రమైన ప్రయత్నం",
     "ఆ పక్షులను నియంత్రించడానికి చేసిన ప్రయత్నాలు పెద్దగా ఫలించలేదు."),
    ("చరిత్రలో వింత సంఘటన",
     "ఈ సంఘటనను గ్రేట్ ఈము వార్ అని పిలుస్తారు.")
]

def run(args):
    subprocess.run(args, check=True)

async def main():
    for i, (title, narration) in enumerate(story):
        await edge_tts.Communicate(
            narration, VOICE
        ).save(f"voice{i}.mp3")

        Path(f"title{i}.txt").write_text(
            title, encoding="utf-8"
        )

        font = "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf"

        colors = [
            "0x142D4E", "0x245C45",
            "0x67452C", "0x423568"
        ]import asyncio
import subprocess
import math
import wave
import array
import edge_tts
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features

W, H = 720, 1280
FPS = 24
VOICE = "te-IN-MohanNeural"

FONT = "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf"

if not features.check("raqm"):
    raise RuntimeError("Pillow RAQM is required for Telugu text.")

title_font = ImageFont.truetype(FONT, 46)
caption_font = ImageFont.truetype(FONT, 35)
brand_font = ImageFont.truetype(
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24
)

story = [
    (
        "ఆస్ట్రేలియాలో వింత కథ!",
        "పంతొమ్మిది వందల ముప్పై రెండులో ఆస్ట్రేలియాలో ఒక విచిత్రమైన సమస్య ఎదురైంది."
    ),
    (
        "రైతులకు పెద్ద సమస్య",
        "వేలాది ఈము పక్షులు రైతుల పంటలను తినేస్తున్నాయి."
    ),
    (
        "ఫలించని ప్రయత్నాలు",
        "ఆ పక్షులను నియంత్రించడానికి చేసిన ప్రయత్నాలు పెద్దగా ఫలించలేదు."
    ),
    (
        "చరిత్రలో వింత సంఘటన",
        "ఈ సంఘటనను గ్రేట్ ఈము వార్ అని పిలుస్తారు."
    )
]

def run(args):
    subprocess.run(args, check=True)

def wrapped_text(draw, text, font, y, color):
    lines = []
    line = ""

    for word in text.split():
        test = (line + " " + word).strip()
        if draw.textlength(test, font=font) > W - 100:
            if line:
                lines.append(line)
            line = word
        else:
            line = test

    if line:
        lines.append(line)

    for line in lines:
        draw.text(
            (W / 2, y),
            line,
            font=font,
            fill=color,
            anchor="mt",
            language="te"
        )
        y += font.size + 22

def bird(d, x, y, scale, t):
    def ellipse(box, color):
        d.ellipse(
            tuple(int(v) for v in box),
            fill=color
        )

    s = scale
    bob = math.sin(t * 7) * 5 * s
    y += bob

    for side in [-1, 1]:
        foot = math.sin(t * 8 + side) * 20 * s
        d.line(
            [
                (x + side * 18 * s, y + 25 * s),
                (x + side * 22 * s + foot, y + 95 * s)
            ],
            fill="#B58A56",
            width=max(2, int(8 * s))
        )

    ellipse(
        (x - 62*s, y - 42*s, x + 62*s, y + 45*s),
        "#725846"
    )
    ellipse(
        (x - 45*s, y - 22*s, x + 25*s, y + 25*s),
        "#A58B70"
    )

    d.line(
        [(x + 40*s, y), (x + 65*s, y - 100*s)],
        fill="#A58B70",
        width=max(2, int(23*s))
    )

    ellipse(
        (x + 43*s, y - 125*s, x + 87*s, y - 82*s),
        "#8B7765"
    )

    d.polygon(
        [
            (x + 82*s, y - 108*s),
            (x + 110*s, y - 98*s),
            (x + 82*s, y - 92*s)
        ],
        fill="#D8A65D"
    )

    ellipse(
        (x + 69*s, y - 114*s, x + 78*s, y - 105*s),
        "#171717"
    )

def farmer(d, x, y):
    d.line(
        [(x-20, y+90), (x-30, y+165)],
        fill="#34495E", width=22
    )
    d.line(
        [(x+20, y+90), (x+30, y+165)],
        fill="#34495E", width=22
    )
    d.rounded_rectangle(
        (x-45, y-10, x+45, y+100),
        radius=20, fill="#D68B45"
    )
    d.ellipse(
        (x-38, y-85, x+38, y-10),
        fill="#E8B78B"
    )
    d.ellipse(
        (x-65, y-95, x+65, y-68),
        fill="#785337"
    )
    d.rounded_rectangle(
        (x-40, y-125, x+40, y-80),
        radius=12, fill="#9C7045"
    )
    for eye in [-12, 12]:
        d.ellipse(
            (x+eye-3, y-53, x+eye+3, y-47),
            fill="#202020"
        )
    d.arc(
        (x-12, y-43, x+12, y-22),
        0, 180, fill="#633C30", width=3
    )

def frame(scene, title, caption, t):
    im = Image.new("RGB", (W, H), "#BDE7F4")
    d = ImageDraw.Draw(im)

    # Sun and moving clouds
    d.ellipse((530, 180, 640, 290), fill="#FFD76A")

    for k in range(3):
        cx = (k * 280 + t * 12) % 1000 - 120
        cy = 260 + k * 45
        d.ellipse(
            (cx, cy, cx+150, cy+65),
            fill="#F8FCFF"
        )

    # Landscape
    d.ellipse((-350, 440, 750, 1040), fill="#91B978")
    d.ellipse((150, 470, 1050, 1100), fill="#729C5D")
    d.rectangle((0, 730, W, H), fill="#CBA46C")

    # Farm crops
    for x in range(25, W, 65):
        for y in [770, 850, 930]:
            d.line(
                [(x, y), (x, y-65)],
                fill="#6E873D", width=6
            )
            d.ellipse(
                (x-18, y-65, x+18, y-28),
                fill="#E6C65D"
            )

    # Illustrated characters
    if scene in [0, 2]:
        farmer(d, 125, 640)

    count = [2, 4, 3, 4][scene]

    for j in range(count):
        x = ((j * 175 + t * 45) % 940) - 110
        y = 660 + (j % 2) * 100
        bird(d, x, y, 0.8, t+j)

    # Telugu title
    d.rounded_rectangle(
        (30, 75, W-30, 205),
        radius=30, fill="#173D45"
    )
    wrapped_text(d, title, title_font, 100, "#FFFFFF")

    # Telugu captions
    d.rounded_rectangle(
        (30, 990, W-30, 1175),
        radius=25, fill="#173D45"
    )
    wrapped_text(
        d, caption, caption_font, 1010, "#FFFFFF"
    )

    d.text(
        (W/2, 1215),
        "FACTBURST DAILY",
        font=brand_font,
        fill="#173D45",
        anchor="mm"
    )

    return im

def duration(file):
    return float(subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        file
    ]).decode().strip())

def make_music(seconds):
    rate = 22050
    notes = [261.63, 329.63, 392.00, 329.63,
             293.66, 349.23, 440.00, 349.23]
    samples = array.array("h")

    for i in range(int(rate * seconds)):
        t = i / rate
        note = notes[int(t / 0.6) % len(notes)]
        phase = t % 0.6
        envelope = min(1, phase * 20) * math.exp(-phase * 4)
        value = math.sin(2 * math.pi * note * t)
        samples.append(int(1300 * value * envelope))

    with wave.open("music.wav", "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(samples.tobytes())

async def main():
    for i, (title, caption) in enumerate(story):
        audio = f"voice{i}.mp3"

        await edge_tts.Communicate(
            caption, VOICE, rate="-5%"
        ).save(audio)

        seconds = duration(audio) + 0.7

        process = subprocess.Popen([
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo",
            "-pixel_format", "rgb24",
            "-video_size", f"{W}x{H}",
            "-framerate", str(FPS),
            "-i", "-",
            "-i", audio,
            "-af", "apad",
            "-t", str(seconds),
            "-c:v", "libx264",
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-ar", "44100",
            "-ac", "2",
            f"scene{i}.mp4"
        ], stdin=subprocess.PIPE)

        for n in range(math.ceil(seconds * FPS)):
            image = frame(i, title, caption, n/FPS)
            process.stdin.write(image.tobytes())

        process.stdin.close()

        if process.wait() != 0:
            raise RuntimeError("Video rendering failed")

    Path("scenes.txt").write_text(
        "\n".join(
            f"file 'scene{i}.mp4'"
            for i in range(len(story))
        )
    )

    run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", "scenes.txt",
        "-c", "copy", "combined.mp4"
    ])

    make_music(duration("combined.mp4"))

    run([
        "ffmpeg", "-y",
        "-i", "combined.mp4",
        "-i", "music.wav",
        "-filter_complex",
        "[1:a]volume=0.35[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "0:v",
        "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-movflags", "+faststart",
        "short.mp4"
    ])

    print("FactBurst Telugu cartoon video generated!")

asyncio.run(main())
