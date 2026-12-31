import math
import numpy as np
import scenes_c

GOLD = (212, 175, 90)
MUSIC = False          # True කළොත් music ආපහු එනවා
MOUTH, FPS = [], 15

def mouth(t):
    i = int(t * FPS)
    return float(MOUTH[i]) if 0 <= i < len(MOUTH) else 0.0

def astrologer(d, cx, cy, t, robe, accent, scale=1.0):
    skin, shade = (198, 148, 108), (164, 116, 84)
    white, soft = (232, 232, 228), (198, 198, 200)
    frame = (58, 36, 18)
    hx = cx + math.sin(t * 1.4) * 2
    hy = cy - 60 + math.sin(t * 1.1) * 3
    def E(x, y, rx, ry, **k):
        d.ellipse((x - rx, y - ry, x + rx, y + ry), **k)
    # body and shawl
    d.polygon([(cx-200, cy+420), (cx-165, cy+150), (cx-95, cy+80), (cx+95, cy+80), (cx+165, cy+150), (cx+200, cy+420)], fill=robe)
    d.rectangle((cx-28, cy+30, cx+28, cy+100), fill=shade)
    for s in (-1, 1):
        d.polygon([(cx+s*45, cy+82), (cx+s*105, cy+88), (cx+s*55, cy+420), (cx+s*5, cy+420)], fill=(226, 218, 196))
        d.line((cx+s*105, cy+88, cx+s*55, cy+420), fill=GOLD, width=5)
        ph = 0 if s < 0 else 1.7
        ex, ey = cx + s*175, cy + 250
        px, py = cx + s*120, cy + 290 - 25*(0.5 + 0.5*math.sin(t*1.8 + ph))
        d.line([(cx+s*135, cy+135), (ex, ey), (px, py)], fill=scenes_c.mix(robe, (0, 0, 0), 0.22), width=48, joint='curve')
        E(px, py, 23, 21, fill=skin)
    # hair, ears, head
    for s in (-1, 1):
        for k in range(5):
            E(hx + s*(78 - k*2), hy - 30 + k*20, 20, 20, fill=white)
        E(hx + s*86, hy + 5, 13, 24, fill=shade)
    E(hx, hy, 80, 100, fill=skin)
    # beard
    for x, y, r in [(-52, 55, 30), (52, 55, 30), (-38, 85, 36), (38, 85, 36), (0, 98, 46), (-18, 128, 30), (18, 128, 30), (0, 148, 24)]:
        E(hx + x, hy + y, r, r, fill=white)
    # nose, mouth, moustache
    d.line([(hx-3, hy-12), (hx-12, hy+24), (hx+10, hy+26)], fill=shade, width=6, joint='curve')
    m = mouth(t)
    if m > 0.05:
        E(hx, hy + 58 + 7*m, 17, 4 + 11*m, fill=(80, 24, 28))
    else:
        d.arc((hx-18, hy+40, hx+18, hy+66), 30, 150, fill=(120, 60, 50), width=4)
    for s in (-1, 1):
        E(hx + s*24, hy + 42, 28, 12, fill=soft)
    # eyes, brows, glasses
    blink = (t % 4.0) > 3.85
    for s in (-1, 1):
        x, y = hx + s*36, hy - 15
        if blink:
            d.line((x-11, y, x+11, y), fill=frame, width=4)
        else:
            E(x, y, 11, 7, fill=(244, 240, 232))
            E(x, y, 5, 5, fill=(45, 30, 20))
        d.arc((x-27, y-48, x+27, y-18), 205, 335, fill=white, width=9)
        d.rounded_rectangle((x-30, y-21, x+30, y+22), radius=17, outline=frame, width=7)
        d.line((x-18, y-6, x-8, y-15), fill=(255, 255, 255), width=3)
        d.line((x + s*30, y-6, hx + s*82, y-2), fill=frame, width=6)
    d.arc((hx-9, hy-27, hx+9, hy-9), 180, 360, fill=frame, width=6)
    E(hx, hy - 60, 6, 9, fill=(160, 30, 30))

# ---------- Sri Lankan style lagna pictures ----------
def E(cx, cy, rx, ry=None, a0=0, a1=360, n=24):
    ry = rx if ry is None else ry
    return [(cx + rx*math.cos(math.radians(a0+(a1-a0)*i/n)), cy + ry*math.sin(math.radians(a0+(a1-a0)*i/n))) for i in range(n+1)]

def L(*p):
    return list(p)

def both(*strokes):
    return list(strokes) + [[(-x, y) for x, y in s] for s in strokes]

def horn():
    return [(.55 + r*math.cos(a), -.2 + r*math.sin(a)) for a, r in
            [(math.radians(215 + 13*i), .42*(1 - i/42)) for i in range(31)]]

SYMBOLS = [
    # ram
    [L((-.25,-.45),(.25,-.45),(.18,.5),(0,.7),(-.18,.5),(-.25,-.45))] + both(horn(), E(.1,-.1,.04)) + [L((-.08,.45),(0,.55),(.08,.45))],
    # bull
    [E(0,-.7,.75,.45,0,180), L((-.35,-.25),(.35,-.25),(.22,.5),(-.22,.5),(-.35,-.25)), E(0,.6,.3,.22)] + both(L((.33,-.18),(.7,-.1),(.3,.05)), E(.14,0,.05), E(.11,.6,.04)),
    # couple
    both(E(.4,-.6,.18), L((.4,-.42),(.15,.45),(.65,.45),(.4,-.42)), L((.28,.45),(.28,.85)), L((.52,.45),(.52,.85)), L((.34,-.2),(0,.1))),
    # crab
    [E(0,.15,.45,.32)] + both(L((.3,-.1),(.6,-.3),(.6,-.55)), E(.6,-.7,.18,.18,-40,250), L((.43,.1),(.75,0),(.9,.2)), L((.4,.3),(.72,.33),(.82,.6)), L((.25,.42),(.45,.65),(.45,.85)), L((.1,-.16),(.15,-.38))),
    # lion
    [[((.9 if i % 2 == 0 else .68)*math.cos(i*math.pi/14), (.9 if i % 2 == 0 else .68)*math.sin(i*math.pi/14)) for i in range(29)], E(0,.02,.45,.5), L((-.1,.08),(.1,.08),(0,.2),(-.1,.08)), L((0,.2),(0,.3))] + both(E(.18,-.13,.06), L((0,.3),(.1,.38),(.22,.3)), L((.12,.2),(.4,.16))),
    # maiden
    [E(0,-.6,.2), E(0,-.6,.3,.3,160,380), L((0,-.4),(-.45,.85),(.45,.85),(0,-.4)), L((-.1,-.2),(-.5,.1)), L((.1,-.2),(.45,0),(.6,-.3)), E(.6,-.45,.14), E(.6,-.45,.04)],
    # scales
    [L((0,-.8),(0,.75)), L((-.35,.75),(.35,.75)), E(0,-.85,.08)] + both(L((0,-.65),(.65,-.65)), L((.65,-.65),(.38,.05),(.92,.05),(.65,-.65)), E(.65,.05,.27,.22,0,180)),
    # scorpion
    [E(0,-.25,.2), E(0,.12,.18), E(.04,.45,.15), E(.2,.68,.13), E(.45,.7,.11), E(.65,.52,.09), L((.7,.42),(.7,.2),(.55,.3))] + both(L((.14,-.38),(.45,-.5),(.45,-.7)), E(.45,-.82,.14,.14,-50,240), L((.18,-.2),(.55,-.15),(.7,.05)), L((.17,.1),(.48,.2),(.55,.4))),
    # bow and arrow
    [E(-.15,.15,.75,.75,225,405), L((-.68,-.38),(.38,.68)), L((-.6,.75),(.7,-.55)), L((.35,-.6),(.75,-.6),(.75,-.2)), L((-.6,.5),(-.6,.75),(-.35,.75))],
    # makara
    [L((-.9,-.05),(-.3,-.35),(.15,-.3),(.45,0),(.7,-.15),(.9,-.55),(.95,0),(.9,.4),(.65,.2),(.35,.4),(-.25,.35),(-.45,.15),(-.9,-.05)), E(-.9,-.22,.17,.17,90,370), L((-.75,.02),(-.65,.14),(-.55,.05),(-.45,.15)), E(-.25,-.12,.08), L((-.15,-.32),(0,-.6),(.15,-.3)), E(.1,.02,.15,.15,-70,70), E(.3,.08,.13,.13,-70,70), L((-.1,.36),(-.2,.65),(0,.6))],
    # pot
    [E(0,.3,.6,.5), L((-.22,-.17),(-.28,-.4),(.28,-.4),(.22,-.17)), E(0,-.42,.38,.08), L((-.56,.15),(.56,.15)), L((-.56,.42),(.56,.42)), L((0,-.5),(-.14,-.7),(0,-.95),(.14,-.7),(0,-.5))] + both(L((.1,-.5),(.3,-.8),(.62,-.75),(.45,-.55),(.1,-.5))),
    # two fish
    [s for cy, k in ((-.4, 1), (.4, -1)) for s in (
        [(k*x, y) for x, y in E(-.15, cy, .55, .28)],
        L((k*.4, cy), (k*.85, cy-.3), (k*.85, cy+.3), (k*.4, cy)),
        E(-.45*k, cy-.05, .05))],
]

def apply(m):
    global FPS
    FPS = m.FPS
    scenes_c.draw_astrologer = astrologer
    scenes_c.mouth_level = mouth
    m.SYMBOLS = SYMBOLS
    Original = m.CompositeAudioClip

    def composite(clips):
        voices = clips[:-1]          # last clip is the music
        end = max(c.start + c.duration for c in voices)
        level = np.zeros(int(end * FPS) + 2)
        step = 8000 / FPS
        for c in voices:
            a = np.vstack(list(c.iter_chunks(fps=8000, chunksize=2000)))
            if a.ndim > 1:
                a = a.mean(axis=1)
            for k in range(int(len(a) / step)):
                seg = a[int(k*step):int((k+1)*step)]
                level[int(c.start*FPS) + k] = np.sqrt(np.mean(seg**2))
        level /= np.percentile(level[level > 0], 90) + 1e-9
        MOUTH[:] = np.where(level < 0.12, 0, np.clip(level, 0, 1))
        return Original(clips if MUSIC else voices)

    m.CompositeAudioClip = composite
