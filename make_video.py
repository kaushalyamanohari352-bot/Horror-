import os, sys, time, base64, requests
from google import genai
from moviepy.editor import (ImageClip, AudioFileClip, CompositeAudioClip,
                            CompositeVideoClip, concatenate_videoclips, afx)
from PIL import Image, ImageDraw, ImageFont, features
import numpy as np

sys.stdout.reconfigure(line_buffering=True)

TTS_MODEL = "gemini-3.8-flash-tts"
VOICE = "Enceladus"
STYLE = ""
WIDTH, HEIGHT = 1080, 1920
FONT_PATH = "/usr/share/fonts/truetype/noto/NotoSansSinhala-Bold.ttf"
PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "")
client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY", ""),
    http_options={"api_version": "v1beta", "timeout": 120000},
)

def read_story(path):
    with open(path, encoding="utf-8-sig") as f:
        lines = [l.strip() for l in f if l.strip()]
    keywords = ["dark house"]
    if lines and lines[0].upper().startswith("KEYWORDS:"):
        keywords = [k.strip() for k in lines[0].split(":", 1)[1].split(",") if k.strip()]
        lines = lines[1:]
    return keywords, lines

def speak(text, out_path):
    item = {"type": "text", "text": text}
    if STYLE:
        item["annotations"] = [{"type": "speech_metadata", "style": STYLE}]
    for attempt in range(4):
        try:
            it = client.interactions.create(
                model=TTS_MODEL,
                input=[{"type": "user_input", "content": [item]}],
                response_format={"type": "audio"},
                generation_config={"speech_config": [{"voice": VOICE}]},
            )
            with open(out_path, "wb") as f:
                f.write(base64.b64decode(it.output_audio.data))
            return
        except Exception as e:
            print("TTS error:", e)
            if attempt < 3:
                time.sleep(20 * (attempt + 1))
    raise RuntimeError("Voice generation failed after several tries")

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
        raise RuntimeError("No images found. Try other KEYWORDS in the story file.")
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
    return clip.fadein(0.5).fadeout(0.5)

def main(story_path, out_path):
    if not os.path.exists(FONT_PATH) or not features.check("raqm"):
        raise RuntimeError("Install fonts-noto-core and libfribidi0 in the workflow file.")
    keywords, lines = read_story(story_path)
    os.makedirs("build", exist_ok=True)
    print("Using voice:", VOICE)
    audio_files = []
    for i, line in enumerate(lines):
        print(f"Voice {i + 1}/{len(lines)}")
        ap = f"build/line{i}.wav"
        speak(line, ap)
        audio_files.append(ap)
        time.sleep(4)
    print("Downloading images")
    images = fetch_images(keywords, len(lines), "build/images")
    clips, audios, credits, t = [], [], [], 0.0
    for i, ap in enumerate(audio_files):
        a = AudioFileClip(ap)
        dur = a.duration + 0.9
        img = images[i % len(images)]
        credits.append(f"{img[1]} | {img[2]}")
        clips.append(make_clip(img[0], dur, lines[i]))
        audios.append(a.set_start(t))
        t += dur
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
