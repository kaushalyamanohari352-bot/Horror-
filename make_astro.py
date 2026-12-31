import os, sys, time, base64, glob, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from google import genai
from moviepy.editor import VideoClip, AudioFileClip, CompositeAudioClip, afx
import scenes_c

sys.stdout.reconfigure(line_buffering=True)

SCENES = dict(scenes_c.SCENES)
KEYWORDS = dict(scenes_c.KEYWORDS)

TTS_MODELS = ['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts']
VOICE_SEARCH = 'bod'
FALLBACK_VOICE = 'Kore'
GREETING = 'අද දවසේ ජ්‍යොතිෂ පලාපල'
W, H = 720, 1280
FPS = 20
INTRO = 4.0
OUTRO = 3.0
client = genai.Client(api_key=os.environ.get('GEMINI_API_KEY', ''), http_options={'api_version': 'v1beta'})

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

def pick_scene(text):
    best, score = 'monday', 0
    for name, words in KEYWORDS.items():
        s = sum(text.count(w) for w in words)
        if s > score:
            best, score = name, s
    return best

def find_voice():
    try:
        resp = client.voices.list(search=VOICE_SEARCH, page_size=50)
        voices = list(resp.voices or [])
        for v in voices:
            if VOICE_SEARCH in (v.display_name or '').lower() and str(v.language_code or '').startswith('si'):
                return v.id
        for v in voices:
            if VOICE_SEARCH in (v.display_name or '').lower():
                return v.id
    except Exception as e:
        print('voice lookup failed:', e)
    print('Using fallback voice', FALLBACK_VOICE)
    return FALLBACK_VOICE

def speak(text, out_path, voice):
    item = {'type': 'text', 'text': text}
    for model in TTS_MODELS:
        for attempt in range(2):
            try:
                it = client.interactions.create(
                    model=model,
                    input=[{'type': 'user_input', 'content': [item]}],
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

def make_music(path, seconds=60, sr=22050):
    """Deep tanpura drone with soft sitar-like plucks, saved as wav."""
    n = int(seconds * sr)
    t = np.arange(n) / sr
    sa = 110.0
    out = np.zeros(n)
    # tanpura drone: Pa, Sa, Sa, low Sa, plucked in a loop of 6 seconds
    pattern = [sa * 1.5, sa * 2, sa * 2, sa]
    step = 1.5
    for k in range(int(seconds / step)):
        f = pattern[k % 4]
        s = int(k * step * sr)
        e = min(n, s + int(4.0 * sr))
        tt = np.arange(e - s) / sr
        env = np.exp(-tt * 0.9)
        tone = sum(np.sin(2 * np.pi * f * h * tt) / h for h in range(1, 7))
        out[s:e] += 0.18 * env * tone
    # soft sitar-like melody, slow and sparse
    notes = [sa * 4, sa * 4.5, sa * 5, sa * 4.5, sa * 4, sa * 3.375, sa * 3, sa * 4]
    for k in range(int(seconds / 3.0)):
        f = notes[k % len(notes)]
        s = int((k * 3.0 + 0.5) * sr)
        e = min(n, s + int(2.8 * sr))
        tt = np.arange(e - s) / sr
        env = np.exp(-tt * 1.6)
        tone = np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * 2 * f * tt) + 0.25 * np.sin(2 * np.pi * 3 * f * tt)
        out[s:e] += 0.09 * env * tone
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.8
    pcm = (out * 32767).astype(np.int16)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())

def load_font(size):
    paths = glob.glob('/usr/share/fonts/**/NotoSansSinhala*Bold*.ttf', recursive=True)
    paths += glob.glob('/usr/share/fonts/**/NotoSansSinhala*.ttf', recursive=True)
    paths += glob.glob('/usr/share/fonts/**/*lklug*.ttf', recursive=True)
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

def wrap(d, text, font, maxw):
    lines, cur = [], ''
    for w in text.split():
        trial = (cur + ' ' + w).strip()
        if d.textlength(trial, font=font) <= maxw:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def make_caption(text, font):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    lines = wrap(d, text, font, W - 120)
    lh = int(getattr(font, 'size', 40) * 1.5)
    y0 = int(H * 0.82)
    d.rounded_rectangle((40, y0, W - 40, y0 + lh * len(lines) + 50), radius=30, fill=(0, 0, 0, 140))
    y = y0 + 25
    for ln in lines:
        w = d.textlength(ln, font=font)
        d.text(((W - w) / 2, y), ln, font=font, fill=(240, 225, 180, 255))
        y += lh
    return ov

def compose_frame(t, total, scene, caps):
    p = clamp((t - 0.3) / (total * 0.85))
    img = scene(t, p, total)
    for s0, s1, ov in caps:
        if s0 <= t <= s1:
            f = clamp(min((t - s0) / 0.4, (s1 - t) / 0.4))
            if f < 1:
                ov = ov.copy()
                ov.putalpha(ov.split()[3].point(lambda v: int(v * f)))
            img = Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB')
    return np.array(img)

def main(story_path, out_path):
    lines = [l.strip() for l in open(story_path, encoding='utf-8') if l.strip()]
    scene_name = None
    if lines and lines[0].upper().startswith('SCENE:'):
        scene_name = lines[0].split(':', 1)[1].strip().lower()
        lines = lines[1:]
    if scene_name not in SCENES:
        scene_name = pick_scene(' '.join(lines))
    print('Scene:', scene_name)
    scene = SCENES[scene_name]
    os.makedirs('build', exist_ok=True)
    voice = find_voice()
    print('Using voice:', voice)
    ap = 'build/astro.wav'
    speak('\n'.join(lines), ap, voice)
    a = AudioFileClip(ap)
    D = a.duration
    print('Voice ready, seconds:', D)
    weights = [len(l) + 8 for l in lines]
    tot = sum(weights)
    starts, acc = [], 0
    for w in weights:
        starts.append(INTRO + D * acc / tot)
        acc += w
    ends = starts[1:] + [INTRO + D + 0.5]
    total = INTRO + D + OUTRO
    font = load_font(46)
    caps = [(0.4, INTRO - 0.4, make_caption(GREETING, font))]
    for line, s0, s1 in zip(lines, starts, ends):
        caps.append((s0 - 0.1, s1, make_caption(line, font)))
    audios = [a.set_start(INTRO)]
    music_path = None
    if os.path.exists('music/astro_bg.mp3'):
        music_path = 'music/astro_bg.mp3'
    else:
        music_path = 'music/astro_bg.wav'
        if not os.path.exists(music_path):
            print('Making music')
            make_music(music_path)
    bg = AudioFileClip(music_path).volumex(0.25)
    audios.append(afx.audio_loop(bg, duration=total))
    video = VideoClip(lambda tt: compose_frame(tt, total, scene, caps), duration=total)
    video = video.set_audio(CompositeAudioClip(audios))
    video.write_videofile(out_path, fps=FPS, codec='libx264', audio_codec='aac', preset='ultrafast', threads=2)

if __name__ == '__main__':
    story = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else 'astro.mp4'
    main(story, out)
