import asyncio
import subprocess
import math
import wave
import array
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont, features

W, H = 720, 1280
FPS = 24
VOICE = "te-IN-MohanNeural"

FONT = "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf"

if not features.check("raqm"):
    raise RuntimeError("RAQM support is required")

title_font = ImageFont.truetype(FONT, 44)
caption_font = ImageFont.truetype(FONT, 34)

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

def text_block(d, text, font, y):
    lines = []
    line = ""

    for word in text.split():
        test = (line + " " + word).strip()
        if d.textlength(test, font=font, language="te") > 600 and line:
            lines.append(line)
            line = word
        else:
            line = test

    if line:
        lines.append(line)

    for line in lines:
        d.text(
            (360, y),
            line,
            font=font,
            fill="white",
            anchor="mt",
            language="te"
        )
        y += font.size + 18

def bird(d, x, y, t):
    y += math.sin(t * 7) * 6

    for side in [-1, 1]:
        foot = math.sin(t * 8 + side) * 18
        d.line(
            [(x + side*18, y+25),
             (x + side*22+foot, y+95)],
            fill="#B58A56",
            width=8
        )

    d.ellipse(
        (x-62, y-42, x+62, y+45),
        fill="#725846"
    )

    d.ellipse(
        (x-45, y-22, x+25, y+25),
        fill="#A58B70"
    )

    d.line(
        [(x+40, y), (x+65, y-100)],
        fill="#A58B70",
        width=23
    )

    d.ellipse(
        (x+43, y-125, x+87, y-82),
        fill="#8B7765"
    )

    d.polygon(
        [(x+82, y-108),
         (x+110, y-98),
         (x+82, y-92)],
        fill="#D8A65D"
    )

    d.ellipse(
        (x+69, y-114, x+78, y-105),
        fill="black"
    )

def farmer(d, x, y):
    d.line(
        [(x-20,y+90),(x-30,y+165)],
        fill="#34495E", width=22
    )

    d.line(
        [(x+20,y+90),(x+30,y+165)],
        fill="#34495E", width=22
    )

    d.rounded_rectangle(
        (x-45,y-10,x+45,y+100),
        radius=20, fill="#D68B45"
    )

    d.ellipse(
        (x-38,y-85,x+38,y-10),
        fill="#E8B78B"
    )

    d.ellipse(
        (x-65,y-95,x+65,y-68),
        fill="#785337"
    )

    d.rounded_rectangle(
        (x-40,y-125,x+40,y-80),
        radius=12, fill="#9C7045"
    )

    for eye in [-12,12]:
        d.ellipse(
            (x+eye-3,y-53,x+eye+3,y-47),
            fill="black"
        )

def frame(scene, title, caption, t):
    im = Image.new("RGB", (W,H), "#BDE7F4")
    d = ImageDraw.Draw(im)

    d.ellipse(
        (530,250,640,360),
        fill="#FFD76A"
    )

    for k in range(3):
        cx = (k*280+t*12)%1000-120
        cy = 300+k*45

        d.ellipse(
            (cx,cy,cx+150,cy+65),
            fill="white"
        )

    d.ellipse(
        (-350,440,750,1040),
        fill="#91B978"
    )

    d.ellipse(
        (150,470,1050,1100),
        fill="#729C5D"
    )

    d.rectangle(
        (0,730,W,H),
        fill="#CBA46C"
    )

    for x in range(25,W,65):
        for y in [770,850,930]:
            d.line(
                [(x,y),(x,y-65)],
                fill="#6E873D",
                width=6
            )

            d.ellipse(
                (x-18,y-65,x+18,y-28),
                fill="#E6C65D"
            )

    if scene in [0,2]:
        farmer(d,125,640)

    for j in range([2,4,3,4][scene]):
        x = ((j*175+t*45)%940)-110
        bird(d,x,660+(j%2)*100,t+j)

    d.rounded_rectangle(
        (30,65,W-30,230),
        radius=30,
        fill="#173D45"
    )

    text_block(d,title,title_font,90)

    d.rounded_rectangle(
        (30,950,W-30,1180),
        radius=25,
        fill="#173D45"
    )

    text_block(d,caption,caption_font,975)

    d.text(
        (360,1215),
        "FACTBURST DAILY",
        fill="#173D45",
        anchor="mm"
    )

    return im

def duration(file):
    return float(subprocess.check_output([
        "ffprobe","-v","error",
        "-show_entries","format=duration",
        "-of","default=noprint_wrappers=1:nokey=1",
        file
    ]).decode().strip())

def make_music(seconds):
    rate = 22050
    notes = [261.63,329.63,392,329.63,
             293.66,349.23,440,349.23]

    samples = array.array("h")

    for i in range(int(rate*seconds)):
        t = i/rate
        note = notes[int(t/0.6)%len(notes)]
        phase = t%0.6

        envelope = min(1,phase*20)*math.exp(-phase*4)

        samples.append(int(
            1300*math.sin(2*math.pi*note*t)*envelope
        ))

    with wave.open("music.wav","wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(samples.tobytes())

async def main():
    for i,(title,caption) in enumerate(story):
        audio = f"voice{i}.mp3"

        await edge_tts.Communicate(
            caption,VOICE,rate="-5%"
        ).save(audio)

        seconds = duration(audio)+0.7

        process = subprocess.Popen([
            "ffmpeg","-y","-loglevel","error",
            "-f","rawvideo",
            "-pixel_format","rgb24",
            "-video_size",f"{W}x{H}",
            "-framerate",str(FPS),
            "-i","-",
            "-i",audio,
            "-af","apad",
            "-t",str(seconds),
            "-c:v","libx264",
            "-preset","fast",
            "-pix_fmt","yuv420p",
            "-c:a","aac",
            "-ar","44100",
            "-ac","2",
            f"scene{i}.mp4"
        ],stdin=subprocess.PIPE)

        for n in range(math.ceil(seconds*FPS)):
            image = frame(i,title,caption,n/FPS)
            process.stdin.write(image.tobytes())

        process.stdin.close()

        if process.wait() != 0:
            raise RuntimeError("Rendering failed")

    Path("scenes.txt").write_text(
        "\n".join(
            f"file 'scene{i}.mp4'"
            for i in range(len(story))
        )
    )

    run([
        "ffmpeg","-y",
        "-f","concat","-safe","0",
        "-i","scenes.txt",
        "-c","copy","combined.mp4"
    ])

    make_music(duration("combined.mp4"))

    run([
        "ffmpeg","-y",
        "-i","combined.mp4",
        "-i","music.wav",
        "-filter_complex",
        "[1:a]volume=0.35[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
        "-map","0:v",
        "-map","[a]",
        "-c:v","copy",
        "-c:a","aac",
        "-movflags","+faststart",
        "short.mp4"
    ])

    print("Video generated successfully!")

asyncio.run(main())
