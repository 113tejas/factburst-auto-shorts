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

import os
VOICE = "Puck"
TTS_MODEL = "gemini-2.5-flash-preview-tts"
FPS = 24
LEAD_IN = 0.06
CTA = "ఇలాంటి facts కోసం subscribe చేయండి."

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

def load_history():
    if not HISTORY.exists():
        return []

    data = json.loads(HISTORY.read_text(encoding="utf-8"))

    if not isinstance(data, list):
        raise ValueError("Invalid topic_history.json")

    return data


def remote_topic(history):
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
    names.sort(key=lambda n: (not n.endswith("flash-lite-latest"), "2.5" in n, "lite" not in n, n))
    if not names:
        raise RuntimeError("No compatible Gemini Flash text model found")
    category = CATEGORIES[len(history)%len(CATEGORIES)]
    prompt = (
        "Create a Telugu-English educational YouTube Short for FactBurst Daily. "
        f"Pick a fresh specific topic only within {category}. "
        "Use respectful family friendly content. Separate faith from documented history. "
        "For health use simple nonclinical awareness with no medical claims, diagnosis or treatments. "
        "No gore, no explicit imagery, no weapons or operational details. "
        "Write Telugu words in Telugu Unicode script, never romanized Telugu. Mix natural English terms in Latin script. No digits in speech. "
        "Name under 28 characters. Start immediately with a surprising specific fact or question; no greeting. Avoid: "
        + json.dumps(history, ensure_ascii=False)
        + "\nReturn JSON: topic, name, hook, facts, visual_topics. "
        "Topic must be an English Wikipedia article title. Name must be short. "
        "Write a compelling curiosity hook and exactly three short facts in natural Telugu-English code-switching. Use English only where it sounds natural; Telugu grammar must sound like everyday conversation. Keep technical terms in English Latin script. Example: Sound మన చెవి వరకు ఎలా travel అవుతుందో తెలుసా? Individual sentences may be entirely Telugu or English; keep the overall narration predominantly Telugu with natural English terms. "
        "Keep total narration under 45 words. Hook must be at most six words and open with the surprising detail, not a generic question. Each fact must be a single short spoken sentence. Each visual query must describe the exact object or action mentioned in its matching sentence; use different subjects or views. Use short energetic sentences, simple English and no tongue twisters. Avoid disputed claims and exaggeration. "
        "Use conversational Telugu with natural English, spell years in spoken Telugu. "
        "visual_topics must contain five English Wikimedia Commons image search phrases, "
        "one for the hook, each of the three facts, and the ending. "
        "Choose concrete, directly relevant subjects with available photographs or historical art."
    )

    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7}}
    global TEXT_MODELS
    TEXT_MODELS = names[:6]
    for model in TEXT_MODELS:
        try:
            print("Trying model:", model, flush=True)
            request = urllib.request.Request(base + model + ":generateContent", data=json.dumps(payload).encode(), headers=headers, method="POST")
            with urllib.request.urlopen(request, timeout=90) as response:
                result = json.load(response)
            raw = "".join(p.get("text", "") for p in result["candidates"][0]["content"]["parts"] if not p.get("thought"))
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
            if not re.search("[ఀ-౿]", speech):
                raise ValueError("Expected Telugu in the overall narration")
            if len(speech.split())>58 or not re.search("[ఀ-౿]",speech) or any(x in speech for x in "<>"):
                raise ValueError("Invalid narration")
            item.update(_category=category,_model=model)
            print("New topic generated successfully", flush=True)
            return item
        except urllib.error.HTTPError as error:
            print("Gemini HTTP error:", error.code, flush=True)
        except Exception as error:
            print("Gemini generation failed:", repr(error), flush=True)
    raise RuntimeError("No Gemini model generated a fresh topic")



TEXT_MODELS = []
BACKUP_QUERIES = [
 ["Brihadisvara Temple Thanjavur exterior", "Rajaraja Chola sculpture", "Brihadisvara Temple vimana", "Great Living Chola Temples"],
 ["menstrual pads packaged", "hand washing soap", "sanitary pad package", "clean water tap"],
 ["octopus underwater", "octopus gills anatomy", "octopus circulatory system diagram", "octopus hemocyanin illustration"],
 ["Indian Army flood rescue", "Indian Army disaster relief", "flood evacuation rescue boat India", "India flood relief supplies"],
 ["man thoughtful portrait", "friends talking together", "two people conversation", "counseling conversation"],
 ["Indian diya oil lamp", "diya festival lamps", "lit oil lamp flame", "traditional Indian oil lamps"],
 ["QR code", "QR code damaged", "QR code error correction diagram", "QR code scanning smartphone"],
 ["woman thoughtful portrait", "woman conversation", "hand stop gesture", "friends talking together"],
 ["mangrove forest", "mangrove coastal habitat", "mangrove aerial roots", "mangrove wildlife"],
 ["Venus planet NASA", "Venus rotation diagram", "Venus planet atmosphere", "Venus orbit Sun diagram"]]

def fallback_topic(history):
    used = {str(x).strip().casefold() for x in history}
    start = len(history) % len(CATEGORIES)
    for offset in range(len(CATEGORIES)):
        idx = (start + offset) % len(CATEGORIES)
        topic,name,hook,facts,_ = CATEGORY_BACKUPS[idx]
        if topic.casefold() not in used:
            return dict(topic=topic,name=name,hook=hook,facts=facts,
                visual_topics=BACKUP_QUERIES[idx]+[BACKUP_QUERIES[idx][0]],
                _category=CATEGORIES[idx],_model=TEXT_MODELS[0] if TEXT_MODELS else "models/gemini-flash-lite-latest",_backup=True)
    for idx,(topic,name,hook,facts) in enumerate(BACKUPS):
        if topic.casefold() not in used:
            return dict(topic=topic,name=name,hook=hook,facts=facts,_category="science",_diagram=idx,_backup=True)
    raise RuntimeError("All unused backup scripts exhausted")

def choose_topic(history):
    import time
    for attempt in range(2):
        try:
            return remote_topic(history)
        except Exception as exc:
            print("Topic generation retry:",repr(exc),flush=True)
            if attempt == 0:
                time.sleep(15)
    print("Using unused backup Telugu-English script",flush=True)
    return fallback_topic(history)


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
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def script_runs(word):
    return re.findall(r"[\u0c00-\u0c7f\u200c\u200d]+|[^\u0c00-\u0c7f\u200c\u200d]+", word)

def draw_text(draw, value, width, top, height, size):
    words = value.split()
    if not words:
        return

    for current_size in range(size, 13, -2):
        lines = []
        line = []
        line_width = 0
        gap = current_size * 0.30

        for word in words:
            font = font_for(word, current_size)
            length = sum(draw.textlength(part, font=font_for(part, current_size)) for part in script_runs(word))

            if line and line_width + length > width - 70:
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
            length > width - 70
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
                offset = x
                for part in script_runs(word):
                    f = font_for(part, current_size)
                    draw.text((offset, y + spacing * 0.73), part, font=f, anchor="ls", fill="white")
                    offset += draw.textlength(part, font=f)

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
        "Group the last two shapes as moving details. Return only arrays, never shape objects, and use numeric coordinates. "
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
        for shape in scene:
            if not isinstance(shape, list) or len(shape) < 4:
                raise ValueError("Invalid shape array")
            kind,color,*points = shape
            if not isinstance(color,str) or not re.fullmatch("#[a-fA-F0-9]{6}",color):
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
 ("Pendulum length","Pendulum","రెండు swings లో ఏది faster గా కదులుతుందో తెలుసా?",
  ["రెండింటినీ ఒకే చిన్న angle నుంచి release చేద్దాం.", "Short rope ఉన్న swing ముందే ఒక cycle పూర్తి చేస్తుంది.", "Rope length నాలుగు రెట్లు పెరిగితే, cycle time దాదాపు రెట్టింపు అవుతుంది."]),
 ("Solar eclipse alignment","Solar eclipse","చిన్న Moon అంత పెద్ద Sun ని ఎలా cover చేస్తుంది?",
  ["Sun చాలా పెద్దది, కానీ మనకి చాలా దూరంలో ఉంది.", "Moon దగ్గరగా ఉండటంతో రెండూ sky లో దాదాపు ఒకే size లో కనిపిస్తాయి.", "Moon మధ్యలోకి వచ్చి Sun ని cover చేస్తే, దాని shadow పడే చోట solar eclipse కనిపిస్తుంది."]),
 ("Binary counting","Binary","మూడు lights తో ఎనిమిది numbers చూపించగలమా?",
  ["Right నుంచి ఒక్కో light value ఒకటి, రెండు, నాలుగు అనుకుందాం.", "First light, last light on అయితే నాలుగు plus ఒకటి, అంటే ఐదు.", "అన్నీ off అయితే zero, అన్నీ on అయితే ఏడు. మొత్తం ఎనిమిది combinations."]),
 ("Sound vibration","Sound Waves","Sound మన చెవి వరకు ఎలా travel అవుతుందో తెలుసా?",
  ["Speaker లో diaphragm ముందుకీ వెనక్కీ వేగంగా vibrate అవుతుంది.", "దాంతో air particles దగ్గరవుతూ, మళ్ళీ దూరమవుతాయి.", "ఈ pressure changes sound waves లా మన చెవి వరకు travel అవుతాయి."])
]

CATEGORY_BACKUPS = [('Brihadisvara Temple', 'Brihadisvara', 'వెయ్యేళ్ల నాటి ఈ temple ప్రత్యేకత ఏంటో తెలుసా?', ['తంజావూరులో రాజరాజ చోళుడు ఈ ఆలయాన్ని నిర్మించాడు.', 'దీని ఎత్తైన విమానం చోళ architecture కి ఉదాహరణ.', 'ఇది UNESCO ప్రపంచ వారసత్వ సంపదలో భాగం.'], ['THANJAVUR', 'CHOLA DYNASTY', 'TEMPLE TOWER', 'WORLD HERITAGE']), ('Menstrual hygiene', 'Period Hygiene', 'Periods సమయంలో hygiene ఎందుకు ముఖ్యం?', ['Pad మార్చే ముందు చేతులు శుభ్రం చేసుకోవాలి.', 'వాడే product సూచనల ప్రకారం మార్చుకోవాలి.', 'శుభ్రమైన నీటితో బయట భాగాన్ని కడగడం సరిపోతుంది.'], ['PERIOD CARE', 'CLEAN HANDS', 'PRODUCT CARE', 'GENTLE HYGIENE']), ('Octopus', 'Octopus', 'Octopus కి మూడు గుండెలు ఉంటాయని తెలుసా?', ['రెండు గుండెలు గిల్స్ కి రక్తాన్ని పంపుతాయి.', 'మూడో గుండె శరీరానికి రక్తాన్ని పంపుతుంది.', 'దాని రక్తంలో copper ఆధారిత ప్రోటీన్ ఉంటుంది.'], ['OCTOPUS', 'TWO HEARTS', 'THIRD HEART', 'BLUE BLOOD']), ('Indian Army flood relief', 'Flood Relief', 'వరదల్లో Indian Army ఏం చేస్తుందో తెలుసా?', ['అవసరమైనప్పుడు సైన్యం సహాయక చర్యల్లో పాల్గొంటుంది.', 'ప్రజలను సురక్షిత ప్రాంతాలకు తరలించడంలో సహాయం చేస్తుంది.', 'స్థానిక అధికారులతో కలిసి అవసరమైన సహాయం అందిస్తుంది.'], ['FLOOD RELIEF', 'RESCUE SUPPORT', 'SAFE SHELTER', 'COORDINATION']), ('Men and emotional support', 'Mental Wellbeing', 'మనసులో బాధ ఉంటే దాచుకోవాల్సిందేనా?', ['భావాలను చెప్పుకోవడం బలహీనత కాదు.', 'నమ్మకమైన వ్యక్తితో మాట్లాడటం ఒక మంచి మొదటి అడుగు.', 'అవసరమైతే mental health నిపుణుడి సహాయం తీసుకోవచ్చు.'], ['EMOTIONS', 'OPEN UP', 'TRUST', 'SUPPORT']), ('Diya tradition', 'Diya', 'దీపం వెలిగించే సంప్రదాయం వెనుక అర్థం తెలుసా?', ['అనేక భారతీయ సంప్రదాయాల్లో దీపానికి ప్రత్యేక స్థానం ఉంది.', 'వెలుగును జ్ఞానానికి ప్రతీకగా భావిస్తారు.', 'పూజా పద్ధతులు ప్రాంతాన్ని బట్టి మారుతాయి.'], ['DIYA', 'TRADITION', 'LIGHT', 'DIVERSITY']), ('QR code error correction', 'QR Code', 'QR code కొంత దెబ్బతిన్నా ఎలా scan అవుతుంది?', ['దానిలో అదనపు సమాచారం కూడా ఉంటుంది.', 'Error correction ద్వారా కొంత పోయిన సమాచారాన్ని తిరిగి పొందవచ్చు.', 'అయితే ఎంత నష్టం తట్టుకుంటుందో code మీద ఆధారపడుతుంది.'], ['QR CODE', 'REDUNDANCY', 'ERROR CORRECTION', 'LIMITS']), ('Women and emotional boundaries', 'Personal Boundaries', 'ప్రతిసారీ అందరికీ yes చెప్పాల్సిన అవసరం ఉందా?', ['మనకు ఏది సౌకర్యంగా ఉందో చెప్పడం ముఖ్యం.', 'గౌరవంగా no చెప్పడం కూడా ఒక boundary.', 'ఒత్తిడి ఎక్కువైతే నమ్మకమైన వ్యక్తితో మాట్లాడవచ్చు.'], ['BOUNDARIES', 'COMFORT', 'SAY NO', 'SUPPORT']), ('Mangrove forests', 'Mangroves', 'ఉప్పు నీటిలో కూడా చెట్లు పెరుగుతాయని తెలుసా?', ['Mangrove చెట్లు తీర ప్రాంతాల్లో పెరుగుతాయి.', 'వాటి వేర్లు అలల ప్రభావాన్ని తగ్గించడంలో సహాయపడతాయి.', 'అనేక జీవులకు ఇవి ఆశ్రయం ఇస్తాయి.'], ['MANGROVES', 'COAST', 'ROOTS', 'HABITAT']), ('Venus rotation', 'Venus', 'Venus మీద ఒక రోజు ఒక సంవత్సరం కంటే ఎక్కువ తెలుసా?', ['ఈ గ్రహం తన అక్షం మీద చాలా నెమ్మదిగా తిరుగుతుంది.', 'ఒక పూర్తి rotation కి దాదాపు రెండు వందల నలభై మూడు భూమి రోజులు పడతాయి.', 'సూర్యుడి చుట్టూ తిరగడానికి దానికంటే తక్కువ సమయం పడుతుంది.'], ['VENUS', 'SLOW ROTATION', 'SIDEREAL DAY', 'ORBIT'])]

def backup(history):
    idx = len(history) % len(CATEGORIES)
    topic,name,hook,facts,labels = CATEGORY_BACKUPS[idx]
    if topic.casefold() in {str(x).strip().casefold() for x in history}:
        raise RuntimeError("Category backup already used; retry remote generation instead of repeating.")
    photos=[]
    used=set()
    credits=[]
    for label in labels:
        pic, credit = (None, None)
        if not any(x in CATEGORIES[idx].lower() for x in ("hygiene", "wellbeing")) and not getattr(get_image,"blocked",False):
            pic, credit = get_image(topic + " " + label, used)
        if pic is not None and credit and len(credit.encode()) <= 830:
            pic.thumbnail((1400,1400)); photos.append(pic); credits.append(credit); continue
        im=Image.new("RGB",(640,640),"#201c31")
        d=ImageDraw.Draw(im)
        d.rounded_rectangle((30,100,610,540),32,outline="#ffcd53",width=5)
        draw_text(d,label,640,100,440,48)
        photos.append(im)
    return dict(topic=topic,name=name,hook=hook,facts=facts,_category=CATEGORIES[idx]),photos+["end"],credits

def diagram(k,t,i):
    im=Image.new("RGBA",(640,640))
    d=ImageDraw.Draw(im)
    gold,red,mint,ink,cream="#FFCD53","#FF664C","#6FE7B7","#201C31","#FFF3D4"
    sin,cos,pi=math.sin,math.cos,math.pi
    beat=int(t/1.6)%2
    def dot(x,y,r,c):
        d.ellipse((x-r,y-r,x+r,y+r),fill=c)
    def box(a,b,c,e,r,color):
        d.rounded_rectangle((a,b,c,e),r,fill=color)
    def label(x,y,s,size=38,color=cream):
        d.text((x,y),s,fill=color,anchor="mm",font=ImageFont.truetype(ENGLISH_FONT,size))
    def rays(x,y,r,n):
        for j in range(n):
            a=j*2*pi/n+t*.28
            d.line([(x+cos(a)*b,y+sin(a)*b) for b in (r,r+14+10*sin(t*5+j))],gold,6)
    def wave(x,y):
        for j in range(4):
            r=24+(j*43+t*91)%172
            d.arc((x-r,y-r,x+r,y+r),-44,44,[cream,mint,gold,red][j],10)
    def ear(x,y):
        # Curved ear outline with an inner fold, lobe and ear canal.
        dot(x,y-53,111,red)
        dot(x,y+65,72,red)
        box(x-85,y-65,x+86,y+69,45,red)
        dot(x,y-53,91,"#FFB080")
        dot(x,y+61,55,"#FFB080")
        box(x-65,y-50,x+68,y+65,33,"#FFB080")
        d.arc((x-68,y-122,x+70,y+17),170,400,ink,13)
        d.arc((x-46,y-66,x+28,y+40),-80,125,ink,13)
        dot(x-39,y+11,16,ink)
    if i==4:
        for j in range(26):
            a=j*2*pi/26+t*.25
            r=202+28*sin(j*7+t*4)
            dot(320+r*cos(a),274+r*sin(a),6+j%5,[red,gold,mint][j%3])
        dot(320,274,173,ink)
        dot(320,274,150,gold)
        label(320,257,"?",204,ink)
        box(95,464,545,572,48,red)
        label(320,516,"SUBSCRIBE",42)
        if beat:
            # The animation invites the viewer, without suggesting a subscription was made.
            box(95,464,545,572,48,ink)
            label(320,516,"FACTBURST DAILY",36)
    elif k==3:
        if i==0 and not beat:
            box(159,68,503,579,49,red)
            box(139,50,483,559,49,ink)
            for y,r in [(161,76),(377,142)]:
                for a,c in [(r,cream),(r-7,ink),(r-20,gold),(r-30,red),(r*.42+7*sin(t*10),ink)]:
                    dot(311,y,a,c)
                dot(311,y,r*.21,mint)
            for j in range(6):
                h=18+22*(1+sin(j+t*8))
                for x in (108-j*15,513+j*15):
                    box(x,377-h,x+9,377+h,4,mint)
        elif i==0:
            for j in range(25):
                h=20+155*abs(sin(j*.38+5*t))*sin(pi*j/25)
                box(37+j*23,310-h,51+j*23,310+h,7,[mint,gold,red][j%3])
            label(320,554,"SOUND",46)
        elif i==1:
            x=405+int(34*sin(t*8))
            box(55,218,190,412,25,ink)
            box(96,240,220,389,16,gold)
            d.polygon([(187,257),(x,114),(x,516),(187,374)],red)
            d.ellipse((x-41,115,x+41,515),fill=cream)
            d.ellipse((x-26,146,x+26,484),fill=ink)
            wave(x+6,315)
            if beat:
                d.line((190,552,486,552),mint,9)
                for a,b in [(190,213),(486,463)]:
                    d.polygon([(a,552),(b,534),(b,570)],mint)
            else:
                label(320,566,"VIBRATION")
        elif i==2:
            count=11 if beat else 21
            for j in range(count):
                x=55+j*530/(count-1)
                dx=23*sin(6*t-x*.026)
                for row in range(6 if beat else 10):
                    y=156+row*(60 if beat else 34)
                    if beat:
                        dot(x,y,3,cream)
                    dot(x+dx,y,14 if beat else 8,gold if cos(6*t-x*.026)>.35 else mint)
            label(320,553,"AIR PARTICLES" if not beat else "BACK & FORTH")
        else:
            ear(471,316)
            if beat:
                for j in range(18):
                    dot(45+j*17,320+38*sin(t*7-j*.53),7,mint)
                dot(431,327,10+6*sin(t*8),gold)
            else:
                wave(114,317)
                box(26,259,102,375,17,ink)
                d.polygon([(65,278),(134,224),(134,410),(65,356)],red)
            label(320,538,"HEARING" if beat else "PRESSURE WAVES")
    elif k==0:
        if i==3:
            for j,(length,c) in enumerate([(115,mint),(460,gold)]):
                y=192+223*j
                box(64,y,64+length,y+30,14,c)
                label(300,y-58,["1x length   1x time","4x length   2x time"][j],34)
                dot(64+length*(1+cos(t*pi*(2-j)))/2,y+15,19,cream)
        elif i==1:
            d.line((320,72,320,494),cream,4)
            for length,c in [(395,gold),(190,mint)]:
                a=.45*cos(t*pi)
                x,y=320+length*sin(a),72+length*cos(a)
                d.line((320,72,x,y),c,8)
                dot(x,y,35,c)
            d.arc((204,-44,436,188),65,115,cream,6)
            label(320,562,"SAME ANGLE")
        else:
            box(38,67,602,87,8,gold)
            for j,(x,L,c) in enumerate([(158,104,mint),(444,416,red)]):
                a=.28*cos(t*pi*(2-j))
                u,v=x+L*sin(a),78+L*cos(a)
                d.line((x,78,u,v),cream,6)
                dot(u,v,33,c)
                if i==2:
                    label(x,562,str(int(t*(2-j)/2))+" rounds",30)
                    d.arc((x-65,247,x+65,377),-90,-90+360*((t*(2-j)/2)%1),c,8)
    elif k==1:
        if i==0:
            rays(215,310,167,22)
            dot(215,310,149,gold)
            dot(505,310,59,cream)
            label(320,552,"SUN    vs    MOON")
        elif i==1:
            dot(42,310,145,gold)
            d.line((202,310,530,310),cream,3)
            dot(207+int(300*(t%2)/2),310,10,red)
            dot(560,310,36,mint)
            label(320,546,"DISTANCE")
        elif i==2:
            for x,c in [(165,gold),(477,cream)]:
                dot(x,315,127,c)
            label(320,544,"APPARENT SIZE")
        else:
            rays(320,320,193,28)
            dot(320,320,181,gold)
            dot(320+261*cos(t*1.14),320,183,ink)
    else:
        val=5 if i==2 else (0 if t<1.6 else 7) if i==3 else int(t*1.7)%8
        if i==3:
            for j in range(8):
                x,y=125+360*(j//4),108+138*(j%4)
                box(x-111,y-48,x+136,y+48,19,ink)
                for n in range(3):
                    dot(x-75+n*52,y,18,gold if j&(4>>n) else "#554659")
                label(x+98,y,str(j),37,mint if int(4*t)%8==j else cream)
        else:
            for j,b in enumerate([4,2,1]):
                x=130+j*190
                if i==1:
                    box(x-88,102,x+88,511,32,ink)
                    label(x,186,str(b),66,gold)
                dot(x,315,74,gold if b&val else ink)
                if b&val:
                    rays(x,315,78,8)
                if i==0:
                    box(x-32,378,x+32,421,8,cream)
                else:
                    label(x,453,str(int(bool(b&val))))
            label(320,560,["= "+str(val),"4     2     1","4 + 1 = 5"][i],45)
    return im

def visuals(item):
    if "_diagram" in item:
        return [(item["_diagram"],i) for i in range(4)]+["end"],[]
    slots=[None]*4
    credits,used=[],set()
    if not any(s in item.get("_category","").lower() for s in ("hygiene","wellbeing","health")):
        for i,q in enumerate(item["visual_topics"][:4]):
            if getattr(get_image,"blocked",False):
                break
            try:
                pic,credit=get_image(q,used)
                if pic is None and not getattr(get_image,"blocked",False):
                    pic,credit=get_image(" ".join(q.split()[:3]),used)
                if pic is not None and len(credit.encode())<=830:
                    pic.thumbnail((1400,1400))
                    slots[i]=pic
                    credits.append(credit)
            except Exception as error:
                print("Visual search:",type(error).__name__)
    if None in slots:
        try:
            for attempt in range(3):
                try:
                    drawings=illustrations(item)
                    break
                except Exception as exc:
                    print("Illustration retry:", repr(exc), flush=True)
                    if attempt == 2:
                        raise
            for i in range(4):
                if slots[i] is None:
                    slots[i]=drawings[i]
        except Exception as error:
            print("Illustrations unavailable:",repr(error))
            return None
    # Compare actual subject images at low resolution, excluding overlays.
    from PIL import ImageChops,ImageStat
    seen=[]
    for shot in slots:
        im=shot if isinstance(shot,Image.Image) else painted(shot,0)
        thumb=im.convert("RGB").resize((32,32))
        if any(sum(ImageStat.Stat(ImageChops.difference(thumb,x)).mean)<16 for x in seen):
            print("Repeated visual detected")
            return None
        seen.append(thumb)
    return slots+["end"],credits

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
    for j in range(0 if isinstance(photo,tuple) or index==4 else 3):
        r=235+47*j+int(14*math.sin(t*2+j))
        d.ellipse((360-r,555-r,360+r,555+r),outline="#bc916f",width=2)
    if isinstance(photo,Image.Image):
        art=photo
    elif photo=="end":
        art=diagram(-1,t,4)
    elif isinstance(photo,tuple):
        art=diagram(photo[0],t,photo[1])
    else:
        art=painted(photo,t)
    scale=1+.075*math.sin(2.2*t+index)+.045*(int(t/1.5)%2)
    pic=ImageOps.contain(art,(int(666*scale),int(660*scale)),Image.Resampling.BILINEAR)
    xy=((w-pic.width)//2+int(13*math.sin(t*1.9)),555-pic.height//2+int(11*math.cos(2*t)))
    bg.paste(pic,xy,pic if pic.mode=="RGBA" else None)
    d.text((360,64),"FACTBURST DAILY",font=ImageFont.truetype(ENGLISH_FONT,25),fill="#ffe197",anchor="mm")
    for j in range(5):
        d.rounded_rectangle((75+j*115,90,181+j*115,96),3,fill="#ffdb7c" if j<=index else "#806a70")
    d.rounded_rectangle((28,912,628,1110),28,fill="#191525")
    for layer,pos in [(card(("FACTBURST" if index==4 else item["name"]),720,100,40),(0,100)),(card(caption,600,190,45),(28,916))]:
        bg.paste(layer,pos,layer)
    return bg

async def create_voice(text, filename):
    import base64
    import wave
    import urllib.error
    key = os.environ["GEMINI_API_KEY"].strip()
    prompt = ("Speak exactly the narration below, like a friendly Telugu YouTube creator. "
              "Natural Telugu-English code switching, clear pronunciation, relaxed but engaging pace, "
              "natural pauses, no extra words or greetings. Maintain the same speaker, pitch, accent, energy and pace throughout, including the final subscribe line. Pause briefly between sentences. Start immediately.\n" + text)
    payload = {"contents": [{"parts": [{"text": prompt}]}],
               "generationConfig": {"responseModalities": ["AUDIO"],
               "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + TTS_MODEL + ":generateContent"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                headers={"x-goog-api-key": key, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as response:
                result = json.load(response)
            part = next(p["inlineData"] for p in result["candidates"][0]["content"]["parts"] if "inlineData" in p)
            pcm = base64.b64decode(part["data"])
            if len(pcm) < 1000 or len(pcm) % 2:
                raise ValueError("Invalid PCM audio")
            with wave.open(filename, "wb") as f:
                f.setnchannels(1); f.setsampwidth(2); f.setframerate(24000); f.writeframes(pcm)
            return
        except urllib.error.HTTPError as e:
            print("Gemini voice HTTP", e.code, flush=True)
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (TimeoutError, urllib.error.URLError) as e:
            print("Voice retry", type(e).__name__, flush=True)
        if attempt < 3:
            await asyncio.sleep(15 * (attempt + 1))
    raise RuntimeError("Puck voice unavailable; no robotic fallback or upload")


def split_narration(source, scenes, kind):
    import wave
    total = duration(source)
    weights = [max(1, len(x.split())) for x in scenes]
    log = subprocess.run(["ffmpeg", "-i", source, "-af", "silencedetect=noise=-35dB:d=0.13", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    starts = re.findall(r"silence_start: ([0-9.]+)", log)
    ends = re.findall(r"silence_end: ([0-9.]+)", log)
    gaps = [(float(a)+float(b))/2 for a,b in zip(starts,ends) if float(b)>float(a)]
    cuts = [0.0]
    for i in range(1,len(scenes)):
        target = total * sum(weights[:i])/sum(weights)
        candidates = [g for g in gaps if cuts[-1]+0.5 < g < total-0.5 and abs(g-target)<min(1.8,total/len(scenes)*0.4)]
        cut = min(candidates,key=lambda g:abs(g-target)) if candidates else target
        cuts.append(max(cuts[-1]+0.1, min(cut,total-0.1*(len(scenes)-i))))
    cuts.append(total)
    with wave.open(source,"rb") as src:
        params=src.getparams(); rate=src.getframerate(); count=src.getnframes()
        for i in range(len(scenes)):
            start=min(count,round(cuts[i]*rate)); end=min(count,round(cuts[i+1]*rate))
            src.setpos(start)
            with wave.open(f"{kind}_{i}.wav","wb") as dst:
                dst.setparams(params); dst.writeframes(src.readframes(end-start))

async def render(item, scenes, photos, kind, w, h):
    files = []
    await create_voice("\n".join(scenes), f"{kind}_full.wav")
    split_narration(f"{kind}_full.wav", scenes, kind)

    for index, narration in enumerate(scenes):
        print(
            f"{kind} scene {index+1}/{len(scenes)}",
            flush=True
        )

        audio = f"{kind}_{index}.wav"
        video = f"{kind}_{index}.mp4"


        voice_seconds = duration(audio)
        lead = LEAD_IN if index == 0 else 0.12
        seconds = math.ceil((lead + voice_seconds + (0.55 if narration.rstrip().endswith("?") else 0.30)) * FPS) / FPS

        words = narration.split()

        captions = [narration]

        process = subprocess.Popen([
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo",
            "-pixel_format", "rgb24",
            "-video_size", f"{w}x{h}",
            "-framerate", str(FPS),
            "-i", "-",
            "-i", audio,
            "-af", f"adelay={round(lead*1000)}:all=1,apad",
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

                part = 0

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
        "-c:v", "copy", "-c:a", "aac",
        "-movflags", "+faststart",
        f"{kind}.mp4"
    )


async def main():
    history = load_history()
    import sys
    if "--sound-preview" in sys.argv:
        topic,name,hook,facts=BACKUPS[3]
        item=dict(topic=topic,name=name,hook=hook,facts=facts)
        photos=[(3,i) for i in range(4)]+["end"]
        scenes=[hook,*facts,CTA]
        p=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s","720x1280","-r",str(FPS),"-i","-","-an","-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart","FactBurst-scenes.mp4"],stdin=subprocess.PIPE)
        for i,scene in enumerate(scenes):
            words=scene.split()
            parts=[" ".join(words[n:n+5]) for n in range(0,len(words),5)]
            for n in range(FPS*3):
                p.stdin.write(frame(item,parts[n*len(parts)//(FPS*3)],photos[i],720,1280,n/FPS,i).tobytes())
        p.stdin.close()
        if p.wait():
            raise RuntimeError("Preview failed")
        return
    item = choose_topic(history)
    result = visuals(item)
    if result is None:
        # Try a fresh original animated science explainer, never a text placeholder.
        used = {str(x).strip().casefold() for x in history}
        for idx,(topic,name,hook,facts) in enumerate(BACKUPS):
            if topic.casefold() not in used:
                item = dict(topic=topic,name=name,hook=hook,facts=facts,_category="science",_diagram=idx)
                result = visuals(item)
                break
    if result is None:
        raise RuntimeError("Scene visuals unavailable; no placeholder video will be uploaded")
    photos, credits = result
    print("Selected category",item.get("_category"),flush=True)
    print("Selected topic",item["topic"],flush=True)
    scenes = [item["hook"], *item["facts"], CTA]
    await render(item, scenes, photos, "short", 720, 1280)
    seconds = duration("short.mp4")
    if seconds > 59:
        ratio = seconds / 58
        if ratio > 1.12:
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
