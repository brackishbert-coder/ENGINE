# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Ron Swansong and his house, drawn with the Doodle Director's pen like the five walkers (sprites.py does those).
Ron: a round-headed figure in a flat hat, orange, in three mouth positions, two eye states, with or without the deed in his hand.
The house: five build stages (stakes, foundation, walls, roof, finished), each its own picture.
These are Claude's placeholder drawings of a character Wes has not drawn. If Wes sends a drawing of Ron, it replaces these.
usage: python3 ron_sprites.py   -> ron_sprites.pkl, ron_sheet.png"""
import sys, math, pickle
sys.path[:0] = ["/home/claude/e96969", "/home/claude/film", "/home/claude/film/ep2"]
import doodle_director as dd
from puppets import S, F
from sprites import eyes, mouth, dark, WHITE
CX, CY = 360, 300
ORANGE = (255, 160, 60)

def ron(m, blink, deed):
    c = ORANGE; it = []
    head = dd.ell(CX, CY - 40, 24, 22, 0, 360, n=30)
    it.append(F(head, dark(c))); it.append(S(head, c, 2.2))
    crown = dd.rect(CX - 17, CY - 92, CX + 17, CY - 66); it.append(F(crown, dark(c))); it.append(S(crown, c, 2.2))
    it.append(S([(CX - 32, CY - 64), (CX + 32, CY - 64)], c, 3.0))
    eyes(it, CX, CY - 44, 9, 5, blink); mouth(it, CX, CY - 28, 6, m, c)
    it.append(S([(CX, CY - 18), (CX, CY + 44)], c, 2.4))
    it.append(S([(CX, CY + 44), (CX - 18, CY + 72)], c, 2.2)); it.append(S([(CX, CY + 44), (CX + 18, CY + 72)], c, 2.2))
    it.append(S([(CX, CY - 8), (CX - 26, CY + 20), (CX - 30, CY + 32)], c, 2.2))
    if deed:
        it.append(S([(CX, CY - 8), (CX + 28, CY + 6)], c, 2.2))
        paper = dd.rect(CX + 24, CY - 8, CX + 52, CY + 24); it.append(F(paper, (60, 50, 30))); it.append(S(paper, (255, 235, 180), 1.8))
        it.append(S([(CX + 29, CY), (CX + 47, CY)], (255, 235, 180), 1.4)); it.append(S([(CX + 29, CY + 8), (CX + 47, CY + 8)], (255, 235, 180), 1.4))
        it.append(S([(CX + 29, CY + 16), (CX + 40, CY + 16)], (255, 235, 180), 1.4))
    else:
        it.append(S([(CX, CY - 8), (CX + 26, CY + 20), (CX + 30, CY + 32)], c, 2.2))
    return it

GY = CY + 40                          # the ground line of the house pictures
def house(stage):
    c = ORANGE; it = []
    L, R_ = CX - 110, CX + 110
    it.append(S([(L - 20, GY), (R_ + 20, GY)], (90, 130, 70), 2.0))                                   # the ground
    if stage == 0:                                                                                      # stakes and string
        for x in (L, R_):
            it.append(S([(x, GY), (x, GY - 30)], c, 3.0)); it.append(S([(x - 5, GY - 30), (x + 5, GY - 30)], c, 2.0))
        it.append(S([(L, GY - 28), (R_, GY - 28)], (240, 240, 240), 1.2)); it.append(S([(L, GY - 4), (R_, GY - 4)], (240, 240, 240), 1.2))
        return it
    slab = dd.rect(L - 6, GY - 12, R_ + 6, GY); it.append(F(slab, (70, 70, 64))); it.append(S(slab, (170, 170, 160), 2.4))
    if stage == 1:
        for k in range(-100, 101, 40): it.append(S([(CX + k, GY - 12), (CX + k, GY - 20)], (170, 170, 160), 1.6))   # rebar ends
        return it
    wall = dd.rect(L, GY - 100, R_, GY - 12); it.append(F(wall, dark(c, .30))); it.append(S(wall, c, 2.6))
    if stage == 2:
        for k in (-60, 0, 60): it.append(S([(CX + k - 14, GY - 100), (CX + k + 14, GY - 12)], dark(c, .8), 1.2))     # frame braces
        return it
    roof = [(L - 14, GY - 100), (CX, GY - 168), (R_ + 14, GY - 100), (L - 14, GY - 100)]
    it.append(F(roof, dark(c, .45))); it.append(S(roof, c, 2.8))
    if stage == 3: return it
    door = dd.rect(CX - 16, GY - 66, CX + 16, GY - 12); it.append(F(door, (40, 20, 8))); it.append(S(door, c, 2.2))
    it.append(F(dd.ell(CX + 9, GY - 38, 2.4, 2.4, n=8), (255, 235, 180)))
    for sx in (-70, 70):
        w = dd.rect(CX + sx - 17, GY - 80, CX + sx + 17, GY - 50); it.append(F(w, (255, 225, 90))); it.append(S(w, c, 2.0))
        it.append(S([(CX + sx, GY - 80), (CX + sx, GY - 50)], c, 1.4)); it.append(S([(CX + sx - 17, GY - 65), (CX + sx + 17, GY - 65)], c, 1.4))
    ch = dd.rect(CX + 52, GY - 170, CX + 72, GY - 124); it.append(F(ch, dark(c, .3))); it.append(S(ch, c, 2.0))
    it.append(S([(CX + 62, GY - 176), (CX + 70, GY - 192), (CX + 58, GY - 206)], (200, 200, 200), 1.6))               # smoke
    return it

def render(items, box):
    D = dd.Director("", None, seed=7); D.group("c", items, layer="sticky")
    im = D.render({"reveal": {"c": 10 ** 6}, "offset": {"c": (0, 0)}, "caption": None, "head": None,
                   "camera": {"flip": 0.0, "cut": False}}, check=False)
    return im.crop(box).copy()

def make():
    out = {}
    for m in range(3):
        for blink in (0, 1):
            for deed in (0, 1): out[("ron", m, blink, deed)] = render(ron(m, blink, deed), (CX - 110, CY - 110, CX + 110, CY + 100))
    for st in range(5): out[("house", st)] = render(house(st), (CX - 150, CY - 180, CX + 150, CY + 60))
    return out

if __name__ == "__main__":
    from PIL import Image
    sp = make(); pickle.dump(sp, open("/home/claude/film/ep2/ron_sprites.pkl", "wb"))
    sheet = Image.new("RGB", (300 * 5 + 220 * 2, 240))
    for st in range(5): sheet.paste(sp[("house", st)], (st * 300, 0))
    sheet.paste(sp[("ron", 0, 0, 0)], (1500, 0)); sheet.paste(sp[("ron", 1, 0, 1)], (1720, 0))
    sheet.save("/home/claude/film/ep2/ron_sheet.png"); print("ok", len(sp), "sprites")
