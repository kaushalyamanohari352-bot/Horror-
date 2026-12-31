import os, sys, time, base64, glob, wave, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from google import genai
from moviepy.editor import VideoClip, AudioFileClip, CompositeAudioClip
import scenes_c

sys.stdout.reconfigure(line_buffering=True)

GREETING = '2027 වාර්ෂික ලග්න පලාපල'   # daily videos: 'අද දවසේ ජ්‍යොතිෂ පලාපල'
NEW_YEAR = True                          # False = normal look
BANNER = 'සුබ අලුත් අවුරුද්දක් 2027'

TTS_MODELS = ['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts']
VOICE_SEARCH, FALLBACK_VOICE = 'bod', 'Kore'
W, H, FPS = 720, 1280, 15
TARGET_MB = 9
INTRO, OUTRO, PAUSE = 4.0, 3.0, 1.2
STEP = 0.02
GOLD = (212, 175, 90)
SIGNS = ['මේෂ', 'වෘෂභ', 'මිථුන', 'කටක', 'සිංහ', 'කන්‍යා', 'තුලා', 'වෘශ්චික', 'ධනු', 'මකර', 'කුම්භ', 'මීන']
MOUTH = []
client = genai.Client(api_key=os.environ.get('GEMINI_API_KEY', ''), http_options={'api_version': 'v1beta'})

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

# ---------- vignette ----------
def build_mask():
    vig = Image.new('L', (W, H), 0)
    vd = ImageDraw.Draw(vig)
    for i in range(60):
        vd.rectangle((i*6, i*10, W-i*6, H-i*10), fill=int(255*min(1.0, i/30)))
    vig = vig.filter(ImageFilter.GaussianBlur(40))
    return vig.point(lambda v: 130 - int(v*130/255))

MASK = build_mask()
BLACK = Image.new('RGB', (W, H), (0, 0, 0))
scenes_c.draw_vignette = lambda img: Image.composite(BLACK, img, MASK)

# ---------- astrologer ----------
def astrologer(d, cx, cy, t, robe, accent, scale=1.0):
    skin, shade = (198, 148, 108), (164, 116, 84)
    white, soft, frame = (232, 232, 228), (198, 198, 200), (58, 36, 18)
    if NEW_YEAR:
        robe = (238, 232, 214)
        shawl = (128, 26, 40)
    else:
        shawl = (226, 218, 196)
    hx = cx + math.sin(t*1.4)*2
    hy = cy - 60 + math.sin(t*1.1)*3
    def el(x, y, rx, ry, **k):
        d.ellipse((x-rx, y-ry, x+rx, y+ry), **k)
    d.polygon([(cx-200, cy+420), (cx-165, cy+150), (cx-95, cy+80), (cx+95, cy+80), (cx+165, cy+150), (cx+200, cy+420)], fill=robe)
    d.rectangle((cx-28, cy+30, cx+28, cy+100), fill=shade)
    for s in (-1, 1):
        d.polygon([(cx+s*45, cy+82), (cx+s*105, cy+88), (cx+s*55, cy+420), (cx+s*5, cy+420)], fill=shawl)
        d.line((cx+s*105, cy+88, cx+s*55, cy+420), fill=GOLD, width=7)
        d.line((cx+s*45, cy+82, cx+s*5, cy+420), fill=GOLD, width=4)
        ph = 0 if s < 0 else 1.7
        px, py = cx+s*120, cy+290 - 25*(0.5+0.5*math.sin(t*1.8+ph))
        d.line([(cx+s*135, cy+135), (cx+s*175, cy+250), (px, py)], fill=scenes_c.mix(robe, (0, 0, 0), 0.2), width=48, joint='curve')
        el(px, py, 23, 21, fill=skin)
    if NEW_YEAR:   # flower garland
        for i in range(29):
            a = math.pi*i/28
            x, y = cx + math.cos(a)*82, cy + 95 + math.sin(a)*150
            el(x, y, 13, 13, fill=(240, 150, 30) if i % 2 else (250, 208, 60))
            el(x, y, 4, 4, fill=(160, 40, 30))
    for s in (-1, 1):
        for k in range(5):
            el(hx+s*(78-k*2), hy-30+k*20, 20, 20, fill=white)
        el(hx+s*86, hy+5, 13, 24, fill=shade)
    el(hx, hy, 80, 100, fill=skin)
    for x, y, r in [(-52, 55, 30), (52, 55, 30), (-38, 85, 36), (38, 85, 36), (0, 98, 46), (-18, 128, 30), (18, 128, 30), (0, 148, 24)]:
        el(hx+x, hy+y, r, r, fill=white)
    d.line([(hx-3, hy-12), (hx-12, hy+24), (hx+10, hy+26)], fill=shade, width=6, joint='curve')
    i = int(t*FPS)
    m = float(MOUTH[i]) if 0 <= i < len(MOUTH) else 0.0
    if m > 0.05:
        el(hx, hy+58+7*m, 17, 4+11*m, fill=(80, 24, 28))
    else:
        d.arc((hx-18, hy+40, hx+18, hy+66), 30, 150, fill=(120, 60, 50), width=4)
    for s in (-1, 1):
        el(hx+s*24, hy+42, 28, 12, fill=soft)
    for s in (-1, 1):
        x, y = hx+s*36, hy-15
        if (t % 4.0) > 3.85:
            d.line((x-11, y, x+11, y), fill=frame, width=4)
        else:
            el(x, y, 11, 7, fill=(244, 240, 232))
            el(x, y, 5, 5, fill=(45, 30, 20))
        d.arc((x-27, y-48, x+27, y-18), 205, 335, fill=white, width=9)
        d.rounded_rectangle((x-30, y-21, x+30, y+22), radius=17, outline=frame, width=7)
        d.line((x-18, y-6, x-8, y-15), fill=(255, 255, 255), width=3)
        d.line((x+s*30, y-6, hx+s*82, y-2), fill=frame, width=6)
    d.arc((hx-9, hy-27, hx+9, hy-9), 180, 360, fill=frame, width=6)
    el(hx, hy-60, 6, 9, fill=(160, 30, 30))

scenes_c.draw_astrologer = astrologer

# ---------- new year decorations ----------
COLORS = [(255, 200, 80), (255, 110, 90), (120, 200, 255), (190, 140, 255), (130, 230, 150)]

def new_year(img, t, font):
    d = ImageDraw.Draw(img)
    for k in range(4):   # fireworks
        n = int((t + k*0.8) / 3.2)
        age = (t + k*0.8) % 3.2
        rnd = random.Random(n*10 + k)
        x, y = rnd.uniform(90, W-90), rnd.uniform(130, 520)
        col = rnd.choice(COLORS)
        if age < 0.6:
            yy = y + (0.6-age)*420
            d.line((x, yy, x, yy+28), fill=col, width=4)
        elif age < 2.2:
            q = (age-0.6)/1.6
            R = 120*(1-(1-q)**3)
            r = 5*(1-q) + 1
            for i in range(22):
                a = i*math.pi/11
                for f in (1.0, 0.6):
                    px, py = x+math.cos(a)*R*f, y+math.sin(a)*R*f + 60*q*q
                    d.ellipse((px-r, py-r, px+r, py+r), fill=col)
    for i in range(45):   # falling gold sparkles
        rnd = random.Random(500+i)
        x = rnd.uniform(40, W-40) + 14*math.sin(t+i)
        y = (rnd.uniform(0, H) + t*rnd.uniform(25, 60)) % H
        r = rnd.uniform(1.5, 4)
        d.polygon([(x, y-r*2), (x+r, y), (x, y+r*2), (x-r, y)], fill=(235, 200, 110))
    for x in (85, W-85):   # oil lamps
        y = 940
        d.pieslice((x-48, y-30, x+48, y+34), 0, 180, fill=(176, 130, 50))
        d.rectangle((x-9, y+32, x+9, y+80), fill=(150, 108, 40))
        d.ellipse((x-36, y+72, x+36, y+92), fill=(176, 130, 50))
        h = 34 + 7*math.sin(t*11+x)
        d.polygon([(x-13, y), (x, y-h), (x+13, y), (x, y+9)], fill=(255, 150, 40))
        d.polygon([(x-6, y), (x, y-h*0.6), (x+6, y)], fill=(255, 232, 140))
    w = d.textlength(BANNER, font=font)
    d.rounded_rectangle(((W-w)/2-24, 44, (W+w)/2+24, 112), radius=30, fill=(100, 18, 32), outline=GOLD, width=3)
    d.text(((W-w)/2, 50), BANNER, font=font, fill=(255, 228, 150))
    return img

# ---------- lagna pictures ----------
def oval(cx, cy, rx, ry=None, a0=0, a1=360, n=24):
    ry = rx if ry is None else ry
    return [(cx+rx*math.cos(math.radians(a0+(a1-a0)*i/n)), cy+ry*math.sin(math.radians(a0+(a1-a0)*i/n))) for i in range(n+1)]

def L(*p):
    return list(p)

def both(*s):
    return list(s) + [[(-x, y) for x, y in a] for a in s]

def horn():
    return [(.55+r*math.cos(a), -.2+r*math.sin(a)) for a, r in [(math.radians(215+13*i), .42*(1-i/42)) for i in range(31)]]

SYMBOLS = [
    [L((-.25,-.45),(.25,-.45),(.18,.5),(0,.7),(-.18,.5),(-.25,-.45))] + both(horn(), oval(.1,-.1,.04)) + [L((-.08,.45),(0,.55),(.08,.45))],
    [oval(0,-.7,.75,.45,0,180), L((-.35,-.25),(.35,-.25),(.22,.5),(-.22,.5),(-.35,-.25)), oval(0,.6,.3,.22)] + both(L((.33,-.18),(.7,-.1),(.3,.05)), oval(.14,0,.05), oval(.11,.6,.04)),
    both(oval(.4,-.6,.18), L((.4,-.42),(.15,.45),(.65,.45),(.4,-.42)), L((.28,.45),(.28,.85)), L((.52,.45),(.52,.85)), L((.34,-.2),(0,.1))),
    [oval(0,.15,.45,.32)] + both(L((.3,-.1),(.6,-.3),(.6,-.55)), oval(.6,-.7,.18,.18,-40,250), L((.43,.1),(.75,0),(.9,.2)), L((.4,.3),(.72,.33),(.82,.6)), L((.25,.42),(.45,.65),(.45,.85)), L((.1,-.16),(.15,-.38))),
    [[((.9 if i % 2 == 0 else .68)*math.cos(i*math.pi/14), (.9 if i % 2 == 0 else .68)*math.sin(i*math.pi/14)) for i in range(29)], oval(0,.02,.45,.5), L((-.1,.08),(.1,.08),(0,.2),(-.1,.08)), L((0,.2),(0,.3))] + both(oval(.18,-.13,.06), L((0,.3),(.1,.38),(.22,.3)), L((.12,.2),(.4,.16))),
    [oval(0,-.6,.2), oval(0,-.6,.3,.3,160,380), L((0,-.4),(-.45,.85),(.45,.85),(0,-.4)), L((-.1,-.2),(-.5,.1)), L((.1,-.2),(.45,0),(.6,-.3)), oval(.6,-.45,.14), oval(.6,-.45,.04)],
    [L((0,-.8),(0,.75)), L((-.35,.75),(.35,.75)), oval(0,-.85,.08)] + both(L((0,-.65),(.65,-.65)), L((.65,-.65),(.38,.05),(.92,.05),(.65,-.65)), oval(.65,.05,.27,.22,0,180)),
    [oval(0,-.25,.2), oval(0,.12,.18), oval(.04,.45,.15), oval(.2,.68,.13), oval(.45,.7,.11), oval(.65,.52,.09), L((.7,.42),(.7,.2),(.55,.3))] + both(L((.14,-.38),(.45,-.5),(.45,-.7)), oval(.45,-.82,.14,.14,-50,240), L((.18,-.2),(.55,-.15),(.7,.05)), L((.17,.1),(.48,.2),(.55,.4))),
    [oval(-.15,.15,.75,.75,225,405), L((-.68,-.38),(.38,.68)), L((-.6,.75),(.7,-.55)), L((.35,-.6),(.75,-.6),(.75,-.2)), L((-.6,.5),(-.6,.75),(-.35,.75))],
    [L((-.9,-.05),(-.3,-.35),(.15,-.3),(.45,0),(.7,-.15),(.9,-.55),(.95,0),(.9,.4),(.65,.2),(.35,.4),(-.25,.35),(-.45,.15),(-.9,-.05)), oval(-.9,-.22,.17,.17,90,370), L((-.75,.02),(-.65,.14),(-.55,.05),(-.45,.15)), oval(-.25,-.12,.08), L((-.15,-.32),(0,-.6),(.15,-.3)), oval(.1,.02,.15,.15,-70,70), oval(.3,.08,.13,.13,-70,70), L((-.1,.36),(-.2,.65),(0,.6))],
    [oval(0,.3,.6,.5), L((-.22,-.17),(-.28,-.4),(.28,-.4),(.22,-.17)), oval(0,-.42,.38,.08), L((-.56,.15),(.56,.15)), L((-.56,.42),(.56,.42)), L((0,-.5),(-.14,-.7),(0,-.95),(.14,-.7),(0,-.5))] + both(L((.1,-.5),(.3,-.8),(.62,-.75),(.45,-.55),(.1,-.5))),
    [s for cy, k in ((-.4, 1), (.4, -1)) for s in ([(k*x, y) for x, y in oval(-.15, cy, .55, .28)], L((k*.4, cy), (k*.85, cy-.3), (k*.85, cy+.3), (k*.4, cy)), oval(-.45*k, cy-.05, .05))],
]

# ---------- section animations ----------
def draw_sign(d, idx, age, cx, cy, font):
    for k in range(12):
        a = age*0.4 + k*math.pi/6
        x, y = cx+math.cos(a)*195, cy+math.sin(a)*195
        r = 7 if k == idx else 3
        d.ellipse((x-r, y-r, x+r, y+r), fill=GOLD)
    r = 170 + 4*math.sin(age*2)
    d.ellipse((cx-r, cy-r, cx+r, cy+r), fill=(8, 8, 18, 250), outline=GOLD, width=3)
    d.ellipse((cx-150, cy-150, cx+150, cy+150), outline=(120, 98, 50), width=1)
    left = int(sum(len(s)-1 for s in SYMBOLS[idx]) * clamp(age/1.8))
    for s in SYMBOLS[idx]:
        n = min(left, len(s)-1)
        if n <= 0:
            break
        d.line([(cx+x*105, cy+y*105) for x, y in s[:n+1]], fill=(236, 205, 125), width=7, joint='curve')
        left -= n
    text = SIGNS[idx] + ' ලග්නය'
    d.text((cx-d.textlength(text, font=font)/2, cy+215), text, font=font, fill=(240, 225, 180))

def draw_rahu(d, age, cx, cy, font):
    d.ellipse((cx-185, cy-185, cx+185, cy+185), fill=(16, 4, 8, 235), outline=(150, 40, 40), width=3)
    d.ellipse((cx-95, cy-95, cx+95, cy+95), fill=(196, 128, 48))
    off = 210*(1-clamp(age/5.0)) + 22*math.sin(age*0.7)
    d.ellipse((cx-92+off, cy-92, cx+92+off, cy+92), fill=(14, 3, 7), outline=(160, 40, 40), width=3)
    for i in range(26):
        a = age*0.9 - i*0.14
        x, y, r = cx+math.cos(a)*168, cy+math.sin(a)*168, 16-i*0.5
        d.ellipse((x-r, y-r, x+r, y+r), fill=(70, 100, 62) if i % 2 else (48, 72, 46))
    text = 'රාහු කාලය'
    d.text((cx-d.textlength(text, font=font)/2, cy+215), text, font=font, fill=(235, 150, 130))

def draw_section(img, key, age, remain, font):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if key == 'rahu':
        draw_rahu(d, age, W//2, 320, font)
    else:
        draw_sign(d, key, age, W//2, 320, font)
    f = clamp(min(age/0.6, remain/0.4))
    if f < 1:
        ov.putalpha(ov.split()[3].point(lambda v: int(v*f)))
    return Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB')

# ---------- story sections ----------
def plain(s):
    return s.replace('\u200d', '')

def group_sections(lines):
    groups, key = [], None
    for line in lines:
        new = key
        sign = [i for i, n in enumerate(SIGNS) if plain(line).startswith(plain(n + ' ලග්නය'))]
        if sign:
            new = sign[0]
        elif 'අවසාන වශයෙන්' in line or 'සූර්යයා' in line or 'ලග්න දොළහ' in line:
            new = None
        elif 'රාහු කාලය' in line and not isinstance(key, int):
            new = 'rahu'
        if not groups or new != key:
            groups.append((new, []))
        groups[-1][1].append(line)
        key = new
    return groups

def split_parts(groups):
    size = [sum(len(l) for l in g[1]) for g in groups]
    if len(groups) < 2:
        return [groups]
    cut = min(range(1, len(groups)), key=lambda i: abs(sum(size[:i]) - sum(size)/2))
    return [groups[:cut], groups[cut:]]

def tts_text(part):
    out = []
    for key, ls in part:
        t = '\n'.join(ls)
        if isinstance(key, int):
            t = t.replace('ලග්නය.', 'ලග්නය. <short pause>', 1)
        out.append(t)
    return '\n<long pause>\n'.join(out)

# ---------- audio analysis ----------
def find_silences(path):
    with wave.open(path, 'rb') as w:
        sr, ch = w.getframerate(), w.getnchannels()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
    data = data[::ch]
    step = int(sr*STEP)
    rms = np.array([np.sqrt(np.mean(data[i:i+step]**2)) for i in range(0, len(data)-step, step)])
    quiet = rms < 0.04*np.percentile(rms, 95)
    res, start = [], None
    for i, q in enumerate(list(quiet) + [False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i-start)*STEP >= 0.35:
                res.append(((start+i)*STEP/2, (i-start)*STEP))
            start = None
    return res

def find_cuts(path, part, D):
    weights = [sum(len(l)+8 for l in g[1]) for g in part]
    silences = find_silences(path)
    cuts, acc, prev = [0.0], 0, 0.0
    for w in weights[:-1]:
        acc += w
        guess = D*acc/sum(weights)
        near = [s for s in silences if s[0] > prev+1.0 and abs(s[0]-guess) < 9]
        if near:
            prev = min(near, key=lambda s: abs(s[0]-guess) - 5*s[1])[0]
        else:
            print('No pause found near', round(guess, 1))
            prev = max(prev+0.5, min(guess, D-0.5))
        cuts.append(prev)
    return cuts + [D]

def envelope(clip):
    a = np.vstack(list(clip.iter_chunks(fps=8000, chunksize=2000)))
    if a.ndim > 1:
        a = a.mean(axis=1)
    return np.array([np.sqrt(np.mean(a[i:i+160]**2)) for i in range(0, len(a)-159, 160)])

def make_mouth(clips, total):
    level = np.zeros(int(total*FPS) + 2)
    for c in clips:
        e = envelope(c)
        for k in range(int(len(e)*STEP*FPS)):
            seg = e[int(k/FPS/STEP):int((k+1)/FPS/STEP)]
            i = int((c.start + k/FPS)*FPS)
            if len(seg) and i < len(level):
                level[i] = seg.mean()
    if level.any():
        level /= np.percentile(level[level > 0], 90)
    MOUTH[:] = np.where(level < 0.12, 0, np.clip(level, 0, 1))

def line_times(lines, clips):
    times, on = [], []
    for c in clips:
        e = envelope(c)
        loud = e > 0.06*np.percentile(e, 95)
        times += [c.start + k*STEP for k in np.nonzero(loud)[0]]
    n = len(times)
    if n == 0:
        return []
    pauses = [(i, times[i-1]+STEP, times[i], times[i]-times[i-1]) for i in range(1, n) if times[i]-times[i-1] >= 0.2]
    weights = [len(l)+8 for l in lines]
    start, done, out = times[0], 0, []
    for k in range(len(lines)-1):
        guess = done + (n-done)*weights[k]/sum(weights[k:])
        near = [p for p in pauses if p[0] > done+25 and abs(p[0]-guess)*STEP < 2.5]
        if near:
            done, end, nxt, _ = min(near, key=lambda p: abs(p[0]-guess)*STEP - 3*min(p[3], 1.0))
        else:
            done = int(min(guess, n-1))
            end = nxt = times[done]
        out.append((start-0.1, end+0.15))
        start = nxt
    out.append((start-0.1, times[-1]+0.4))
    return out

# ---------- voice and captions ----------
def find_voice():
    try:
        voices = list(client.voices.list(search=VOICE_SEARCH, page_size=50).voices or [])
        found = [v for v in voices if VOICE_SEARCH in (v.display_name or '').lower()]
        si = [v for v in found if str(v.language_code or '').startswith('si')]
        if si or found:
            return (si or found)[0].id
    except Exception as e:
        print('voice lookup failed:', e)
    return FALLBACK_VOICE

def speak(text, out_path, voice):
    for model in TTS_MODELS:
        for attempt in range(2):
            try:
                it = client.interactions.create(
                    model=model,
                    input=[{'type': 'user_input', 'content': [{'type': 'text', 'text': text}]}],
                    response_format={'type': 'audio'},
                    generation_config={'speech_config': [{'voice': voice}]},
                )
                with open(out_path, 'wb') as f:
                    f.write(base64.b64decode(it.output_audio.data))
                print('Voice made with', model)
                return
            except Exception as e:
                msg = str(e)
                print('TTS error with', model, ':', msg[:200])
                if '429' in msg or 'RESOURCE_EXHAUSTED' in msg or 'quota' in msg.lower():
                    break
                time.sleep(15)
    raise RuntimeError('All voice models failed. The daily limit may be used up. Try again tomorrow.')

def load_font(size):
    paths = []
    for p in ['NotoSansSinhala*Bold*.ttf', 'NotoSansSinhala*.ttf', '*lklug*.ttf']:
        paths += glob.glob('/usr/share/fonts/**/' + p, recursive=True)
    for c in paths:
        try:
            return ImageFont.truetype(c, size, layout_engine=ImageFont.Layout.RAQM)
        except Exception:
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    print('No Sinhala font found')
    return ImageFont.load_default()

def make_caption(text, font):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    lines, cur = [], ''
    for w in text.split():
        trial = (cur + ' ' + w).strip()
        if d.textlength(trial, font=font) <= W-120:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    lines.append(cur)
    lh = int(getattr(font, 'size', 40)*1.5)
    y = H - (lh*len(lines)+50) - 40
    d.rounded_rectangle((40, y, W-40, y+lh*len(lines)+50), radius=30, fill=(0, 0, 0, 150))
    y += 25
    for ln in lines:
        d.text(((W-d.textlength(ln, font=font))/2, y), ln, font=font, fill=(240, 225, 180, 255))
        y += lh
    return ov

def compose_frame(t, total, scene, caps, sections, title_font, banner_font):
    img = scene(t, clamp((t-0.3)/(total*0.85)), total)
    if NEW_YEAR:
        img = new_year(img, t, banner_font)
    for s0, s1, key in sections:
        if s0 <= t < s1:
            img = draw_section(img, key, t-s0, s1-t, title_font)
    for s0, s1, ov in caps:
        if s0 <= t <= s1:
            f = clamp(min((t-s0)/0.15, (s1-t)/0.15))
            if f < 1:
                ov = ov.copy()
                ov.putalpha(ov.split()[3].point(lambda v: int(v*f)))
            img = Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB')
            break
    return np.array(img)

def main(story_path, out_path):
    lines = [l.strip() for l in open(story_path, encoding='utf-8-sig') if l.strip()]
    name = None
    if lines and lines[0].upper().startswith('SCENE:'):
        name = lines[0].split(':', 1)[1].strip().lower()
        lines = lines[1:]
    if name not in scenes_c.SCENES:
        name = 'thursday'
    scene = scenes_c.SCENES[name]
    os.makedirs('build', exist_ok=True)
    voice = find_voice()

    font, title_font, banner_font = load_font(46), load_font(54), load_font(36)
    caps = [(0.4, INTRO-0.4, make_caption(GREETING, font))]
    audios, sections = [], []
    pos = INTRO
    for n, part in enumerate(split_parts(group_sections(lines)), 1):
        ap = 'build/astro_%d.wav' % n
        print('Making voice part', n)
        speak(tts_text(part), ap, voice)
        a = AudioFileClip(ap)
        cuts = find_cuts(ap, part, a.duration)
        clips, part_lines = [], []
        for (key, ls), c0, c1 in zip(part, cuts, cuts[1:]):
            clips.append(a.subclip(c0, c1).set_start(pos))
            if key is not None:
                sections.append((pos-PAUSE*0.6, pos+c1-c0, key))
            part_lines += ls
            pos += c1 - c0 + PAUSE
        for line, (s0, s1) in zip(part_lines, line_times(part_lines, clips)):
            caps.append((s0, s1, make_caption(line, font)))
        audios += clips

    total = pos - PAUSE + OUTRO
    print('Video seconds:', total)
    make_mouth(audios, total)
    video = VideoClip(lambda t: compose_frame(t, total, scene, caps, sections, title_font, banner_font), duration=total)
    video = video.set_audio(CompositeAudioClip(audios))
    kbps = max(80, int(TARGET_MB*8192/total) - 48)
    video.write_videofile(out_path, fps=FPS, codec='libx264', audio_codec='aac',
                          bitrate='%dk' % kbps, audio_bitrate='48k',
                          preset='veryfast', threads=2,
                          ffmpeg_params=['-pix_fmt', 'yuv420p', '-movflags', '+faststart'])
    print('Size MB:', round(os.path.getsize(out_path)/1048576, 1))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'astro.mp4')
