# Prepare the replacement using the latest uploaded script.
from pathlib import Path
import ast
p = Path('/mnt/data/Pasted text(6).txt')
s = p.read_text()
s = s.replace('import random\n', 'import random\nimport re\n', 1)
s = s.replace('"Connect successive facts naturally without repeating introductions."', '''"Connect successive facts naturally without repeating introductions. "
        "For hook and facts, spell all numbers, dates, years, decimals and units "
        "as natural spoken Telugu words, never as digits. "
        "Write foreign names and abbreviations phonetically in Telugu script. "
        "For example, Voyager 1 is వాయేజర్ వన్ and 1977 is "
        "పంతొమ్మిది వందల డెబ్బై ఏడు. Preserve the exact factual meaning. "
        "Keep the topic field in English for Wikipedia lookup."''', 1)
s = s.replace('async def create_voice(text, filename):', '''def speech_text(text):
    text = re.sub(r"(?i)\\bVoyager\\s*[-–]?\\s*1\\b|వా[యో]+జర్\\s*[-–]?\\s*1\\b|వోయేజర్\\s*[-–]?\\s*1\\b", "వాయేజర్ వన్", text)
    text = re.sub(r"(?i)\\bVoyager\\s*[-–]?\\s*2\\b|వాయేజర్\\s*[-–]?\\s*2\\b|వోయేజర్\\s*[-–]?\\s*2\\b", "వాయేజర్ టూ", text)
    text = re.sub(r"(?<!\\d)1977(?!\\d)", "పంతొమ్మిది వందల డెబ్బై ఏడు", text)
    text = re.sub(r"(?i)\\bNASA\\b", "నాసా", text)
    return text

async def create_voice(text, filename):
    text = speech_text(text)''', 1)
s = s.replace('rate="+0%", pitch="+2Hz"', 'rate="-8%", pitch="+2Hz"', 1)
s = s.replace('0.45 if narration.rstrip().endswith("?") else 0.18', '0.55 if narration.rstrip().endswith("?") else 0.30', 1)
tree = ast.parse(s)
compile(s, 'generate_video.py', 'exec')
ns = {'re': __import__('re')}
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'speech_text'], type_ignores=[]), '<test>', 'exec'), ns)
assert ns['speech_text']('Voyager 1 1977 NASA') == 'వాయేజర్ వన్ పంతొమ్మిది వందల డెబ్బై ఏడు నాసా'
out = Path('/mnt/data/generate_video.py')
out.write_text(s, encoding='utf-8')
print("Replacement file created; syntax and sample pronunciation text checks passed.")
