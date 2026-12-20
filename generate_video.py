import subprocess
import wave
import math
import array
from pathlib import Path

story = [
    ("The Great Emu War", 
     "In 1932, Australia faced an unusual problem."),
    ("Thousands of emus!",
     "Thousands of emus were damaging farmers' crops."),
    ("An unexpected outcome",
     "Efforts to control the birds were largely unsuccessful."),
    ("History is surprising!",
     "Today, the episode is remembered as the Great Emu War.")
]

def run(args):
    subprocess.run(args, check=True)

for i, (title, narration) in enumerate(story):
    run([
        "espeak-ng", "-v", "en-us",
        "-s", "145", "-w", f"voice{i}.wav",
        narration
    ])

    with wave.open(f"voice{i}.wav", "rb") as audio:
        duration = audio.getnframes() / audio.getframerate() + 0.8

    Path(f"title{i}.txt").write_text(title)
    Path(f"caption{i}.txt").write_text(narration)

    colors = ["0x203A43", "0x345B46",
              "0x493657", "0x243B55"]

    filters = (
        "drawbox=x=80:y=350:w=920:h=1100:"
        "color=white@0.08:t=fill,"
        f"drawtext=textfile=title{i}.txt:"
        "fontsize=65:fontcolor=yellow:"
        "x=(w-tw)/2:y=450:"
        "alpha='min(1,t*2)',"
        "drawtext=text='FACTBURST DAILY':"
        "fontsize=42:fontcolor=white:"
        "x=(w-tw)/2:y=1600,"
        "drawtext=text='HISTORY SHORTS':"
        "fontsize=50:fontcolor=white:"
        "x=(w-tw)/2:y=850:"
        "alpha='min(1,t)'"
    )

    run([
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"color=c={colors[i]}:s=1080x1920:r=30",
        "-i", f"voice{i}.wav",
        "-vf", filters,
        "-af", "apad",
        "-t", str(duration),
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

print("History Short generated successfully!")
