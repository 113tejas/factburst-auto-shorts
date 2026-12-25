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
    category = CATEGORIES[TODAY.toordinal()%len(CATEGORIES)]
    prompt = (
        "Create a Telugu-English educational YouTube Short for FactBurst Daily. "
        f"Pick a fresh specific topic only within {category}. "
        "Use respectful family friendly content. Separate faith from documented history. "
        "For health use simple nonclinical awareness with no medical claims, diagnosis or treatments. "
        "No gore, no explicit imagery, no weapons or operational details. "
        "Use familiar spoken Telugu mixed with English, no digits in speech. "
        "Name under 28 characters. Start with a brief curiosity question. Avoid: "
        + json.dumps(history, ensure_ascii=False)
        + "\nReturn JSON: topic, name, hook, facts, visual_topics. "
        "Topic must be an English Wikipedia article title. Name must be short. "
        "Write a compelling natural Telugu hook and exactly three short facts. "
        "Keep total narration under 58 words. Avoid disputed claims and exaggeration. "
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
            speech=" ".join([item["hook"],*facts])
            if len(speech.split())>66 or not re.search("[ఀ-౿]",speech) or any(x in speech for x in "<>"):
                raise ValueError("Invalid narration")
            item.update(_category=category,_model=model)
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
        "iiprop": "url|extmetadata", "iiurlwidth": 960
    })
    try:
        req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + params, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as response:
            pages = json.load(response).get("query", {}).get("pages", {})
        for page in sorted(pages.values(), key=lambda p: p.get("index", 999))[:8]:
            if page["pageid"] in used:
                continue
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata", {})
            license_name = meta.get("LicenseShortName", {}).get("value", "").lower()
            if license_name not in ("public domain", "cc0", "cc0 1.0", "cc by 4.0", "cc by 3.0", "cc by 2.0"):
                continue
            try:
                req = urllib.request.Request(info.get("thumburl") or info["url"], headers=headers)
                with urllib.request.urlopen(req, timeout=10) as response:
                    photo = Image.open(BytesIO(response.read(15000000))).convert("RGB")
                if min(photo.size) < 300:
                    continue
                used.add(page["pageid"])
                artist = html.unescape(re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Unknown")))
                if license_name.startswith("cc by ") and artist.strip() in ("", "Unknown"):
                    continue
                credit = f"{page['title']} — {artist}; {license_name}; {info['descriptionurl']}"
                if license_name.startswith("cc by "):
                    version = license_name.split()[-1]
                    credit += f"; https://creativecommons.org/licenses/by/{version}/"
                return photo, credit + "; cropped/animated"
            except Exception as error:
                if getattr(error,"code",None) in (403,429):
                    get_image.blocked=True
                    break
                print("Image candidate rejected:", type(error).__name__)
    except Exception as error:
        get_image.blocked=True
        print("Commons search failed:", getattr(error,"code",type(error).__name__))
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


from functools import lru_cache

CATEGORIES = ["Indian temples and architecture", "women's everyday hygiene",
              "animals", "Indian Army disaster relief", "men's mental wellbeing",
              "Indian traditions and devotion", "everyday technology",
              "women's mental wellbeing", "nature", "space science"]

def illustrations(item):
    """Ask for drawing data only. No generated code is ever executed."""
    import os
    prompt = (
        "Design four clear distinct flat vector illustrations for these four lines. "
        "Depict the actual subject or a precise visual analogy. No text, symbols of violence, "
        "nudity or graphic content. Use respectful objects for health. "
        "Return JSON object with key drawings, array of four scenes. Each scene is an array "
        "of 8 to 16 overlapping shapes in back-to-front order. Artboard 100 by 100, "
        "origin top left. Subject large and centered, dark background already provided. "
        "Use bright contrasting hex colors. Each shape is one array, exactly like "
        '["ellipse","#ffcc44",10,20,90,80] or ["rect","#228844",5,5,95,12] '
        'using bounding corners or ["poly","#ff8855",20,20,80,50,20,80] using vertices. '
        "Group the last two shapes as moving details. "
        + json.dumps([item["topic"],item["hook"],*item["facts"]],ensure_ascii=False))
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/"+item["_model"]+":generateContent",
        data=json.dumps({"contents":[{"parts":[{"text":prompt}]}],
                         "generationConfig":{"responseMimeType":"application/json"}}).encode(),
        headers={"x-goog-api-key":os.environ["GEMINI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=65) as response:
        parts=json.load(response)["candidates"][0]["content"]["parts"]
    scenes=json.loads("".join(p.get("text","") for p in parts if not p.get("thought")))["drawings"]
    if len(scenes)!=4:
        raise ValueError("Incomplete storyboard")
    for scene in scenes:
        if not 4<=len(scene)<=32:
            raise ValueError("Invalid drawing")
        for kind,color,*points in scene:
            if not re.fullmatch("#[a-fA-F0-9]{6}",color):
                raise ValueError("Invalid color")
            if not ((kind in ("rect","ellipse") and len(points)==4) or
                    (kind=="poly" and 6<=len(points)<=60 and len(points)%2==0)):
                raise ValueError("Invalid shape")
            if not all(isinstance(p,(int,float)) and 0<=p<=100 for p in points):
                raise ValueError("Invalid points")
    return scenes

def painted(shapes,t):
    im=Image.new("RGBA",(640,640))
    d=ImageDraw.Draw(im)
    for i,(kind,color,*coords) in enumerate(shapes):
        offset=8*math.sin(t*4) if i>=len(shapes)-2 else 0
        pts=[(round(20+x*6),round(20+y*6+offset)) for x,y in zip(coords[::2],coords[1::2])]
        if kind=="poly":
            d.polygon(pts,fill=color)
        else:
            (a,b),(c,e)=pts
            box=(min(a,c),min(b,e),max(a,c),max(b,e))
            (d.ellipse if kind=="ellipse" else d.rectangle)(box,fill=color)
    return im

# Original animated visual explainers when both remote visual sources fail.
BACKUPS=[
 ("Pendulum length","Pendulum","రెండు ఉయ్యాలల్లో ఏది వేగంగా ఊగుతుంది?",
  ["రెండింటినీ ఒకే చిన్న angle నుంచి వదిలామని ఊహించండి.",
   "చిన్న తాడున్న ఉయ్యాల ముందే ఒక round పూర్తి చేస్తుంది.",
   "తాడు పొడవు నాలుగు రెట్లయితే, ఒక round కి దాదాపు రెట్టింపు time పడుతుంది."]),
 ("Solar eclipse alignment","Solar eclipse","చిన్న Moon అంత పెద్ద Sun ని ఎలా కప్పేస్తుంది?",
  ["సూర్యుడు చాలా పెద్దవాడు. కానీ మనకి చాలా దూరంలో ఉన్నాడు.",
   "చంద్రుడు దగ్గరగా ఉండటంతో రెండూ ఆకాశంలో దాదాపు ఒకే size లో కనిపిస్తాయి.",
   "చంద్రుడు మధ్యలోకి వచ్చి సూర్యుడిని కప్పినప్పుడు, దాని నీడ పడే చోట solar eclipse కనిపిస్తుంది."]),
 ("Binary counting","Binary","మూడు లైట్లతో ఎనిమిది numbers చూపించగలమా?",
  ["కుడి నుంచి ఒక్కో light విలువ ఒకటి, రెండు, నాలుగు అనుకుందాం.",
   "మొదటి లైట్, చివరి లైట్ వెలిగితే నాలుగు ప్లస్ ఒకటి, అంటే ఐదు.",
   "అన్నీ ఆఫ్ అయితే సున్నా. అన్నీ ఆన్ అయితే ఏడు. మొత్తం ఎనిమిది combinations."]),
 ("Sound vibration","Sound waves","స్పీకర్ లో పాట వస్తే గాలి ఏం చేస్తుంది?",
  ["స్పీకర్ ముందు భాగం ముందుకీ వెనక్కీ వేగంగా కదులుతుంది.",
   "దగ్గర్లో గాలి కణాలు ఒకదానికొకటి దగ్గరవుతూ, మళ్ళీ దూరమవుతాయి.",
   "ఈ pressure మార్పులు wave లా మన చెవి వరకు ప్రయాణిస్తాయి. అదే sound."])
]

def backup(history):
    used=[str(x).casefold().strip() for x in history]
    for j in range(len(BACKUPS)):
        k=(TODAY.toordinal()+j)%len(BACKUPS)
        topic,name,hook,facts=BACKUPS[k]
        if topic.casefold() not in used:
            return dict(topic=topic,name=name,hook=hook,facts=facts),[k]*5,[]
    raise RuntimeError("All offline stories used and remote services unavailable. Avoiding a duplicate.")

def diagram(k,t,i):
    im=Image.new("RGBA",(640,640))
    d=ImageDraw.Draw(im)
    gold,coral,mint="#ffda75","#ff795d","#73e6c4"
    def disk(x,y,r,c):
        d.ellipse((x-r,y-r,x+r,y+r),fill=c)
    def label(x,y,s,size=40):
        d.text((x,y),s,fill="white",anchor="mm",font=ImageFont.truetype(ENGLISH_FONT,size))
    if k==0:
        d.rounded_rectangle((45,65,595,82),8,fill=gold)
        for x,L,c in [(160,105,mint),(465,420,coral)]:
            a=.28*math.cos(t*math.pi*(2 if L==105 else 1))
            u,v=x+L*math.sin(a),80+L*math.cos(a)
            d.line((x,80,u,v),fill="white",width=5)
            disk(x,80,9,gold)
            disk(u,v,34,c)
            label(x,580,"1x" if L==105 else "4x")
    elif k==1:
        x=320+290*math.cos(t*1.2+i)
        for n in range(24):
            a=math.pi*n/12+t*.16
            d.line([(320+r*math.cos(a),320+r*math.sin(a)) for r in [205,232+12*math.sin(t*4)]],gold,6)
        disk(320,320,185,gold)
        disk(320,320,166,"#ff9d37")
        disk(x,320,183,"#241939")
    elif k==2:
        val=5 if i==2 else (0 if t<2 else 7) if i==3 else int(t*1.6)%8
        for j,b in enumerate([4,2,1]):
            x=130+j*190
            label(x,145,str(b))
            disk(x,305,80,"#554058")
            disk(x,305,68,gold if b&val else "#231b32")
            label(x,445,str(int(bool(b&val))))
        label(320,560,"= "+str(val),64)
    else:
        d.polygon([(25,265),(80,265),(147,195),(147,445),(80,375),(25,375)],fill=coral)
        u=165+10*math.sin(7*t)
        d.line((u,190,u,450),gold,9)
        for j in range(22):
            x=206+18*j+12*math.sin(t*7-j*.56)
            for y in range(230,430,30):
                disk(x,y,5,mint)
    return im

def square_scene(t, i):
    """Stylized town square for the dancing plague story."""
    im = Image.new("RGBA", (640,640))
    d = ImageDraw.Draw(im)
    d.ellipse((8,8,632,632), fill="#384369")
    d.ellipse((380,55,492,167), fill="#ffdf9b")
    for j,x in enumerate(range(95,580,112)):
        y = [246,198,153,216,255][j]
        d.rectangle((x-54,y,x+54,402),fill=["#d18a62","#edc994"][j%2])
        d.polygon([(x-60,y),(x,y-86),(x+60,y)],fill="#773e50")
        for a in (-27,27):
            d.rectangle((x+a-10,y+16,x+a+10,y+57),fill="#3d304c")
        d.rounded_rectangle((x-21,326,x+21,402),15,fill="#563846")
    d.ellipse((16,364,624,582),fill="#a56759")
    for y in range(412,548,34):
        d.line((100,y,540,y),fill="#cc8970",width=2)
    for j,(x,y) in enumerate([(136,451),(504,451),(236,521),(404,521),(320,470)]):
        if i == 1 and j != 4:
            continue
        phase = 5*t+j*2+i
        sway = math.sin(phase)
        u,v = x+12*sway,y-90-10*abs(sway)
        d.ellipse((x-42,y-6,x+42,y+7),fill="#71424a")
        for side in (-1,1):
            lift = max(0,side*sway)
            d.line([(u,v+40),(x+side*19,y-22-18*lift),(x+side*26,y-5-21*lift)],fill="#271e39",width=11)
            d.line([(u,v),(u+side*34,v-10),(u+side*48,v-26-28*side*sway)],fill="#ffd5aa",width=10)
        d.polygon([(u-14,v-5),(u+14,v-5),(x+32,v+55),(x-32,v+55)],
                  fill=["#74dbc9","#fdaf45","#ab9bff","#ff7867","#ffe492"][j])
        d.ellipse((u-17,v-40,u+17,v-6),fill="#ffcca0")
        d.pieslice((u-20,v-45,u+20,v-12),180,360,fill="#322035")
    return im

def visuals(item):
    photos, credits, used = [], [], set()
    category=item.get("_category","")
    if not any(s in category for s in ("hygiene","wellbeing")):
        for q in dict.fromkeys([item["topic"],*item["visual_topics"]]):
            try:
                photo,credit=get_image(q,used)
            except Exception as exc:
                print("Image unavailable",type(exc).__name__)
                continue
            if photo is not None and len(credit.encode())<=830:
                photo.thumbnail((1400,1400))
                photos.append(photo)
                credits.append(credit)
            if len(photos)>=4 or getattr(get_image,"blocked",False):
                break
    if len(photos)<4:
        try:
            drawings=illustrations(item)
            photos.extend(drawings[len(photos):])
        except Exception as exc:
            print("Illustration service unavailable",type(exc).__name__,flush=True)
    if len(photos) < 4 and re.search(r"dancing[ -]+(plague|mania|epidemic)", item["topic"]+" "+item["name"],re.I):
        print("Using animated town square for missing scenes", flush=True)
        photos.extend(["town_square"]*(5-len(photos)))
    if not photos:
        return None
    return [photos[i%len(photos)] for i in range(5)],credits

@lru_cache(maxsize=12)
def backdrop(index):
    colors=[("#351631","#9c3d40"),("#102d27","#137568"),("#392342","#94455c"),
            ("#292038","#8c5728"),("#371d31","#893945")]
    a,b=colors[index%5]
    im=Image.new("RGB",(1,2))
    im.putpixel((0,0),tuple(bytes.fromhex(a[1:])))
    im.putpixel((0,1),tuple(bytes.fromhex(b[1:])))
    return im.resize((720,1280))

@lru_cache(maxsize=64)
def card(s,width,height,size):
    im=Image.new("RGBA",(width,height))
    draw_text(ImageDraw.Draw(im),s,width,0,height,size)
    return im

def frame(item, caption, photo, w, h, t, index):
    bg=backdrop(index).copy()
    d=ImageDraw.Draw(bg)
    for j in range(3):
        r=235+47*j+int(14*math.sin(t*2+j))
        d.ellipse((360-r,555-r,360+r,555+r),outline="#bc916f",width=2)
    if isinstance(photo,Image.Image):
        art=photo
    elif photo == "town_square":
        art=square_scene(t,index)
    elif isinstance(photo,int):
        art=diagram(photo,t,index)
    else:
        art=painted(photo,t)
    scale=1+.075*math.sin(1.7*t+index)+.045*(int(t/2)%2)
    pic=ImageOps.contain(art,(int(666*scale),int(660*scale)),Image.Resampling.BILINEAR)
    xy=((w-pic.width)//2+int(13*math.sin(t*1.9)),555-pic.height//2+int(11*math.cos(2*t)))
    bg.paste(pic,xy,pic if pic.mode=="RGBA" else None)
    d.text((360,64),"FACTBURST DAILY",font=ImageFont.truetype(ENGLISH_FONT,25),fill="#ffe197",anchor="mm")
    for j in range(5):
        d.rounded_rectangle((75+j*115,90,181+j*115,96),3,fill="#ffdb7c" if j<=index else "#806a70")
    d.rounded_rectangle((28,912,628,1110),28,fill="#191525")
    for layer,pos in [(card(item["name"],720,100,40),(0,100)),(card(caption,600,190,45),(28,916))]:
        bg.paste(layer,pos,layer)
    return bg

async def create_voice(text, filename):
    import edge_tts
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
            " ".join(words[j:j+5])
            for j in range(0, len(words), 5)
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
                    int(t / voice_seconds * len(words)) // 5
                )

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
    print("FactBurst visual fallback v2", flush=True)
    history = load_history()
    try:
        item = choose_topic(history)
        result = visuals(item)
    except Exception as exc:
        print("Remote generation unavailable",type(exc).__name__,flush=True)
        result = None
    if result is None:
        item, photos, credits = backup(history)
        print("Using original offline animation",flush=True)
    else:
        photos, credits = result
    print("Selected topic",item["topic"],flush=True)
    scenes = [item["hook"], *item["facts"], "నచ్చితే FactBurst Daily ని subscribe చేసుకోండి."]
    await render(item, scenes, photos, "short", 720, 1280)
    seconds = duration("short.mp4")
    if seconds > 59:
        ratio = seconds / 58
        if ratio > 1.35:
            raise RuntimeError("Narration too long for clear speech")
        run("ffmpeg","-y","-loglevel","error","-i","short.mp4",
            "-vf",f"setpts=PTS/{ratio}","-af",f"atempo={ratio}",
            "-c:v","libx264","-preset","veryfast","-c:a","aac","scaled.mp4")
        Path("scaled.mp4").replace("short.mp4")
    metadata = {
        "topic": item["topic"],
        "title": item["hook"][:85],
        "description": item["hook"] + "\n#TeluguFacts #FactBurstDaily #Shorts" + ("\n\nImage credits:\n" + "\n".join(credits) if credits else "")
    }
    metadata["description"]=metadata["description"].replace("<","(").replace(">",")")
    if len(metadata["description"].encode()) > 5000:
        raise RuntimeError("Image credits exceed YouTube description limit")
    Path("video_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    HISTORY.write_text(json.dumps(history + [item["topic"]], ensure_ascii=False, indent=2), encoding="utf-8")
    print("Short generated successfully!")


if __name__ == "__main__":
    asyncio.run(main())
