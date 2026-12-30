import os, sys, time, base64, signal, requests
from google import genai
from moviepy.editor import (ImageClip, AudioFileClip, CompositeAudioClip,
                            CompositeVideoClip, concatenate_videoclips, afx)
from PIL import Image, ImageDraw, ImageFont
import numpy as np

sys.stdout.reconfigure(line_buffering=True)

TTS_MODELS = ["gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview"]
VOICE = "Enceladus"
VOICE_REQUESTS = 2
TIMEOUT = 240
WIDTH, HEIGHT = 1080, 1920
FONT_PATH = "/usr/share/fonts/truetype/noto/NotoSansSinhala-Bold.ttf"
PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "")
client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY", ""),
    http_options={"api_version": "v1beta"},
)

class Stuck(BaseException):
    pass

def on_alarm(signum, frame):
    raise Stuck(f"No answer in {TIMEOUT} seconds (probably rate limit)")

signal.signal(signal.SIGALRM, on_alarm)

def read_story(path):
    with open(path, encoding="utf-8-sig") as f:
        lines = [l.strip() for l in f if l.strip()]
    keywords = ["dark house"]
    if lines and lines[0].upper().startswith("KEYWORDS:"):
        keywords = [k.strip() for k in lines[0].split(":", 1)[1].split(",") if k.strip()]
        lines = lines[1:]
    return keywords, lines

def speak(text, out_path):
    for model in TTS_MODELS:
        try:
            signal.alarm(TIMEOUT)
            it = client.interactions.create(
                model=model,
                input=[{"type": "user_input",
                        "content": [{"type": "text", "text": text}]}],
                response_format={"type": "audio"},
                generation_config={"speech_config": [{"voice": VOICE}]},
            )
            with open(out_path, "wb") as f:
                f.write(base64.b64decode(it.output_audio.data))
            print("Voice made with", model)
            return
        except (Exception, Stuck) as e:
            print("Model failed:", model, e)
        finally:
            signal.alarm(0)
    raise RuntimeError("All voice models failed")

def fetch_images(keywords, count, folder):
    os.makedirs(folder, exist_ok=True)
    paths = []
    per_key = max(3, count // len(keywords) + 1)
    for kw in keywords:
        r = requests.get("https://pixabay.com/api/",
                         params={"key": PIXABAY_KEY, "q": kw, "image_type": "photo",
                                 "orientation": "vertical", "safesearch": "true",
                                 "per_page": per_key}, timeout=60)
        r.raise_for_status()
        for p in r.json().get("hits", [])[:per_key]:
            url = p.get("largeImageURL")
            if not url:
                continue
            fp = os.path.join(folder, f"{p['id']}.jpg")
            with open(fp, "wb") as f:
                f.write(requests.get(url, timeout=60).content)
            paths.append((fp, p.get("pageURL", ""), p.get("user", "")))
    if not paths:
        raise RuntimeError("No images found. Try other KEYWORDS.")
    return paths

def make_caption(text, duration):
    font = ImageFont.truetype(FONT_PATH, 64)
    rows, row = [], ""
    for word in text.split():
        test = (row + " " + word).strip()
        if row and font.getlength(test) > WIDTH - 140:
            rows.append(row)
            row = word
        else:
            row = test
    rows.append(row)
    img = Image.new("RGBA", (WIDTH, 100 * len(rows) + 60), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for n, r in enumerate(rows):
        draw.text((WIDTH // 2, 80 + 100 * n), r, font=font, fill="white",
                  anchor="mm", stroke_width=5, stroke_fill="black")
    clip = ImageClip(np.array(img)).set_duration(duration)
    return clip.set_position(("center", int(HEIGHT * 0.60)))

def make_clip(img_path, duration, text):
    img = Image.open(img_path).convert("RGB").resize((WIDTH, HEIGHT))
    zoom = ImageClip(np.array(img)).set_duration(duration)
    zoom = zoom.resize(lambda t: 1 + 0.06 * t / duration).set_position("center")
    clip = CompositeVideoClip([zoom, make_caption(text, duration)],
                              size=(WIDTH, HEIGHT)).set_duration(duration)
    return clip.fadein(0.3).fadeout(0.3)

def main(story_path, out_path):
    keywords, lines = read_story(story_path)
    os.makedirs("build", exist_ok=True)
    size = max(1, -(-len(lines) // VOICE_REQUESTS))
    groups = [lines[i:i + size] for i in range(0, len(lines), size)]
    audio_files = []
    for i, group in enumerate(groups):
        print(f"Voice part {i + 1}/{len(groups)}")
        ap = f"build/part{i}.wav"
        speak("\n".join(group), ap)
        audio_files.append(ap)
        if i < len(groups) - 1:
            time.sleep(25)
    print("Downloading images")
    images = fetch_images(keywords, len(lines), "build/images")
    clips, audios, credits, t, n = [], [], [], 0.0, 0
    for group, ap in zip(groups, audio_files):
        a = AudioFileClip(ap)
        audios.append(a.set_start(t))
        total = sum(len(l) for l in group)
        for j, line in enumerate(group):
            dur = a.duration * len(line) / total
            if j == len(group) - 1:
                dur += 0.6
            img = images[n % len(images)]
            credits.append(f"{img[1]} | {img[2]}")
            clips.append(make_clip(img[0], dur, line))
            t += dur
            n += 1
    video = concatenate_videoclips(clips, method="compose")
    voice_track = CompositeAudioClip(audios)
    if os.path.exists("music/bg.mp3"):
        bg = AudioFileClip("music/bg.mp3").volumex(0.12)
        bg = afx.audio_loop(bg, duration=video.duration)
        voice_track = CompositeAudioClip([voice_track, bg])
    video = video.set_audio(voice_track)
    print("Writing video")
    video.write_videofile(out_path, fps=24, codec="libx264", audio_codec="aac")
    with open(out_path + ".credits.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(credits))

if __name__ == "__main__":
    story = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "output.mp4"
    main(story, out)
