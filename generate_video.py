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
        ]

        filters = (
            "drawbox=x=60:y=300:w=960:h=1250:"
            "color=white@0.08:t=fill,"
            "drawbox=x=120:y=800:w=840:h=400:"
            "color=0xD8B477:t=fill,"
            "drawbox=x=150:y=850:w=780:h=300:"
            "color=0x76965C:t=fill,"
            f"drawtext=fontfile={font}:"
            f"textfile=title{i}.txt:"
            "fontsize=62:fontcolor=white:"
            "x=(w-tw)/2:y=450:"
            "alpha='min(1,t*2)',"
            "drawtext=text='FACTBURST DAILY':"
            "fontsize=48:fontcolor=white:"
            "x=(w-tw)/2:y=1650"
        )

        run([
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"color=c={colors[i]}:s=1080x1920:r=30",
            "-i", f"voice{i}.mp3",
            "-vf", filters,
            "-shortest",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            f"scene{i}.mp4"
        ])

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
        "-c", "copy", "short.mp4"
    ])

    print("Telugu Short generated successfully!")

asyncio.run(main())
