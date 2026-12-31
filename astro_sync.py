import numpy as np

STEP = 0.02   # seconds

def voiced_frames(clips):
    times, voiced = [], []
    for c in clips:
        a = np.vstack(list(c.iter_chunks(fps=8000, chunksize=2000)))
        if a.ndim > 1:
            a = a.mean(axis=1)
        rms = np.array([np.sqrt(np.mean(a[i:i+160]**2)) for i in range(0, len(a)-159, 160)])
        on = rms > 0.06 * np.percentile(rms, 95)
        times += [c.start + k*STEP for k in range(len(on))] + [c.start + len(on)*STEP]
        voiced += list(on) + [False]
    return times, voiced

def retime(caps, idx, clips):
    times, voiced = voiced_frames(clips)
    on = [i for i, v in enumerate(voiced) if v]
    if not on:
        return
    # pauses: (speech before it, start time, end time, length)
    pauses = []
    for n in range(1, len(on)):
        a, b = on[n-1], on[n]
        if (b - a - 1) * STEP >= 0.18:
            pauses.append((n, times[a+1], times[b], (b - a - 1) * STEP))
    weights = [caps[i][1] - caps[i][0] for i in idx]
    start, done = times[on[0]], 0
    for k, i in enumerate(idx):
        ov = caps[i][2]
        if k == len(idx) - 1:
            caps[i] = (start - 0.1, times[on[-1]] + 0.4, ov)
            break
        guess = done + (len(on) - done) * weights[k] / sum(weights[k:])
        near = [p for p in pauses if p[0] > done + 25 and abs(p[0] - guess) * STEP < 2.5]
        if near:
            best = min(near, key=lambda p: abs(p[0] - guess)*STEP - 3*min(p[3], 1.0))
            done, end, nxt = best[0], best[1], best[2]
        else:
            done = int(min(guess, len(on) - 1))
            end = nxt = times[on[done]]
        caps[i] = (start - 0.1, end + 0.15, ov)
        start = nxt

def apply(m):
    voices, fixed = [], []
    composite, frame = m.CompositeAudioClip, m.compose_frame

    def capture(clips):
        voices[:] = clips[:-1]       # last clip is the music
        return composite(clips)

    def compose(t, total, scene, caps, sections, font):
        if not fixed:
            fixed.append(True)
            for name in dict.fromkeys(c.filename for c in voices):
                part = [c for c in voices if c.filename == name]
                lo, hi = part[0].start, part[-1].start + part[-1].duration
                idx = [i for i in range(1, len(caps)) if lo - 0.01 <= caps[i][0] < hi - 0.01]
                if idx:
                    retime(caps, idx, part)
        return frame(t, total, scene, caps, sections, font)

    m.CompositeAudioClip = capture
    m.compose_frame = compose
