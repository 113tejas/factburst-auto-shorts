import subprocess

fact = "Did you know? Octopuses have three hearts!"

subprocess.run([
    "ffmpeg", "-y",
    "-f", "lavfi",
    "-i", "color=c=0x101827:s=1080x1920:r=30",
    "-vf",
    "drawtext=text='Did you know?':"
    "fontsize=80:fontcolor=yellow:"
    "x=(w-tw)/2:y=600,"
    "drawtext=text='Octopuses have':"
    "fontsize=65:fontcolor=white:"
    "x=(w-tw)/2:y=850,"
    "drawtext=text='three hearts!':"
    "fontsize=65:fontcolor=white:"
    "x=(w-tw)/2:y=950,"
    "drawtext=text='FactBurst Daily':"
    "fontsize=45:fontcolor=white:"
    "x=(w-tw)/2:y=1650",
    "-t", "30",
    "-c:v", "libx264",
    "-pix_fmt", "yuv420p",
    "short.mp4"
], check=True)

print("Video generated successfully!")
