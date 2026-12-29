import asyncio, os, sys, requests
import edge_tts
from moviepy.editor import (ImageClip, AudioFileClip, CompositeAudioClip,
                            concatenate_videoclips, afx)
from PIL import Image
import numpy as np

VOICE = "si-LK-SameeraNeural"
RATE = "-22%"
PITCH = "-14Hz"
VOLUME = "+0%"
WIDTH, HEIGHT = 1080, 1920
PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "")

def read_story(path):
    lines = [l.strip() for l in open(path, encoding="utf-8") if l.strip()]
    keywords = ["dark house"]
    if lines and lines[0].upper().startswith("KEYWORDS:"):
        keywords = [k.strip() for k in lines[0].split(":", 1)[1].split(",")]
        lines = lines[1:]
    return keywords, lines

async def speak(text, out_path):
    comm = edge_tts.Communicate(text, VOICE, rate=RATE, pitch=PITCH, volume=VOLUME)
    await comm.save(out_path)

def fetch_images(keywords, count, folder):
    os.makedirs(folder, exist_ok=True)
    paths = []
    per_key = max(3, count // len(keywords) + 1)
    for kw in keywords:
        r = requests.get("https://pixabay.com/api/",
                         params={"key": PIXABAY_KEY, "q": kw, "image_type": "photo",
                                 "orientation": "vertical", "safesearch": "true",
                                 "per_page": max(3, per_key)})
        r.raise_for_status()
        for p in r.json().get("hits", [])[:per_key]:
            url = p.get("largeImageURL")
            if not url:
                continue
            fp = os.path.join(folder, f"{p['id']}.jpg")
            with open(fp, "wb") as f:
                f.write(requests.get(url).content)
            paths.append((fp, p.get("pageURL", ""), p.get("user", "")))
    if not paths:
        raise RuntimeError("No images found. Try other KEYWORDS in the story file.")
    return paths

def make_clip(img_path, duration):
    img = Image.open(img_path).convert("RGB").resize((WIDTH, HEIGHT))
    arr = np.array(img)
    clip = ImageClip(arr).set_duration(duration)
    clip = clip.resize(lambda t: 1 + 0.06 * t / duration)
    clip = clip.set_position("center")
    return clip.fadein(0.5).fadeout(0.5)

async def main(story_path, out_path):
    keywords, lines = read_story(story_path)
    os.makedirs("build", exist_ok=True)
    audio_files = []
    for i, line in enumerate(lines):
        ap = f"build/line{i}.mp3"
        await speak(line, ap)
        audio_files.append(ap)
    images = fetch_images(keywords, len(lines), "build/images")
    clips, audios, t = [], [], 0.0
    credits = []
    for i, ap in enumerate(audio_files):
        a = AudioFileClip(ap)
        dur = a.duration + 0.9
        img = images[i % len(images)]
        credits.append(f"{img[1]} | {img[2]}")
        clips.append(make_clip(img[0], dur))
        audios.append(a.set_start(t))
        t += dur
    video = concatenate_videoclips(clips, method="compose")
    voice = CompositeAudioClip(audios)
    if os.path.exists("music/bg.mp3"):
        bg = AudioFileClip("music/bg.mp3").volumex(0.12)
        bg = afx.audio_loop(bg, duration=video.duration)
        voice = CompositeAudioClip([voice, bg])
    video = video.set_audio(voice)
    video.write_videofile(out_path, fps=24, codec="libx264", audio_codec="aac")
    with open(out_path + ".credits.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(credits))

if __name__ == "__main__":
    story = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "output.mp4"
    asyncio.run(main(story, out))
