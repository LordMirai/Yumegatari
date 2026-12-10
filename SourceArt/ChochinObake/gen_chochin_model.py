"""Procedural Chochin-obake (haunted paper lantern) for Yumegatari.

Outputs (units = centimetres, Z-up, face looks down +X, pivot = top of hanging hook):
  SM_ChochinObake.obj / .mtl
  T_ChochinObake_D.png   base colour atlas (2048x2048)
  T_ChochinObake_E.png   emissive mask atlas (2048x2048)

Atlas layout (rows of the image, top = v 1.0):
  rows    0-1023  paper body (wraps 360 deg, face centred at u = 0.5)
  rows 1024-1535  black lacquered wood (caps + hook)
  rows 1536-2047  tongue
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)
S = 2048

# ---------------------------------------------------------------- geometry
verts, uvs, faces = [], [], []          # faces: list of (v_idx, uv_idx) triples


def add_v(p, uv):
    verts.append(tuple(p)); uvs.append(tuple(uv)); return len(verts) - 1


def grid(rows, cols, pos_fn, uv_fn, wrap=True, flip=False):
    """rows x cols grid of vertices, quads between them."""
    idx = [[add_v(pos_fn(i, j), uv_fn(i, j)) for j in range(cols + 1)] for i in range(rows + 1)]
    for i in range(rows):
        for j in range(cols):
            a, b, c, d = idx[i][j], idx[i][j + 1], idx[i + 1][j + 1], idx[i + 1][j]
            if flip:
                faces.append((a, c, b)); faces.append((a, d, c))
            else:
                faces.append((a, b, c)); faces.append((a, c, d))


def atlas_v(region, t):
    """map t in [0,1] to the atlas region's v range."""
    lo, hi = {"paper": (0.5, 1.0), "wood": (0.25, 0.5), "tongue": (0.0, 0.25)}[region]
    return lo + (hi - lo) * t


# --- paper body: surface of revolution with horizontal ribs
H, R, R_OPEN = 50.0, 19.0, 10.5
TOP = -10.0                      # body top z (hook + cap sit above)
NRIB = 22
SEG_U, SEG_V = 64, 110


def body_r(t):                   # t: 0 bottom .. 1 top
    e = 1.0 - (2 * t - 1) ** 2
    r = R_OPEN + (R - R_OPEN) * math.sqrt(max(e, 0.0))
    rib = 0.035 * (0.5 + 0.5 * math.cos(2 * math.pi * NRIB * t))   # bulge between ribs
    return r * (1 + rib * math.sqrt(max(e, 0.0)))


def body_pos(i, j):
    t = i / SEG_V
    a = 2 * math.pi * j / SEG_U - math.pi          # j=SEG_U/2 -> angle 0 -> +X (face)
    r = body_r(t)
    return (r * math.cos(a), r * math.sin(a), TOP - H + H * t)


grid(SEG_V, SEG_U, body_pos, lambda i, j: (j / SEG_U, atlas_v("paper", i / SEG_V)))
# inner wall (so it reads from inside/top too)
grid(SEG_V, SEG_U, lambda i, j: tuple(np.array(body_pos(i, j)) * [0.97, 0.97, 1]),
     lambda i, j: (j / SEG_U, atlas_v("paper", i / SEG_V)), flip=True)


# --- lacquered rings (top + bottom)
def ring(z0, z1, r_out, r_in, seg=64):
    prof = [(r_in, z0), (r_out, z0), (r_out, z1), (r_in, z1), (r_in, z0)]
    n = len(prof) - 1
    for k in range(n):
        (ra, za), (rb, zb) = prof[k], prof[k + 1]
        grid(1, seg,
             lambda i, j, ra=ra, za=za, rb=rb, zb=zb: (
                 (ra if i == 0 else rb) * math.cos(2 * math.pi * j / seg),
                 (ra if i == 0 else rb) * math.sin(2 * math.pi * j / seg),
                 za if i == 0 else zb),
             lambda i, j, k=k: (j / seg, atlas_v("wood", (k + i) / n)))


ring(TOP - 1.0, TOP + 4.0, R_OPEN + 1.2, R_OPEN - 1.0)              # top cap
ring(TOP - H - 3.0, TOP - H + 1.0, R_OPEN + 1.2, R_OPEN - 1.0)      # bottom cap
# bottom disc (closed base)
grid(1, 48, lambda i, j: ((R_OPEN - 0.5) * (1 - i) * math.cos(2 * math.pi * j / 48),
                          (R_OPEN - 0.5) * (1 - i) * math.sin(2 * math.pi * j / 48), TOP - H - 3.0),
     lambda i, j: (j / 48, atlas_v("wood", 0.1 + 0.2 * i)), flip=True)

# --- hanging stem + hook ring (pivot = top of hook at z=0)
ring(TOP + 4.0, -4.5, 1.2, 0.8, seg=16)
TR, tr = 2.6, 0.55
grid(16, 32, lambda i, j: (
    0.0 + (TR + tr * math.cos(2 * math.pi * i / 16)) * math.sin(2 * math.pi * j / 32),
    tr * math.sin(2 * math.pi * i / 16),
    -TR + (TR + tr * math.cos(2 * math.pi * i / 16)) * math.cos(2 * math.pi * j / 32)),
     lambda i, j: (j / 32, atlas_v("wood", i / 16)))

# --- tongue: flattened tapered tube that lolls out of the mouth and curls
MOUTH_T = 0.30                                   # height fraction of mouth centre
mz = TOP - H + H * MOUTH_T
mr = body_r(MOUTH_T)


def tongue_centre(s):
    # out of the mouth, droop down, small curl forward at the tip
    x = mr - 1.0 + 15.0 * math.sin(s * math.pi * 0.55)
    z = mz - 3.0 - 30.0 * s ** 1.6 + 6.0 * max(0.0, s - 0.8) ** 1.2 * 5
    y = 2.0 * math.sin(s * math.pi * 1.3)
    return np.array([x, y, z])


TS, TC = 40, 20
def tongue_pos(i, j):
    s = i / TS
    c = tongue_centre(s)
    ahead = tongue_centre(min(s + 0.02, 1)) - tongue_centre(max(s - 0.02, 0))
    tdir = ahead / np.linalg.norm(ahead)
    side = np.array([0.0, 1.0, 0.0])
    up = np.cross(tdir, side); up /= np.linalg.norm(up)
    side = np.cross(up, tdir)
    w = 4.2 * (1 - 0.45 * s) * (1 - (s > 0.93) * ((s - 0.93) / 0.07) ** 2 * 0.9)
    th = 1.1 * (1 - 0.4 * s) * (1 - (s > 0.93) * ((s - 0.93) / 0.07) ** 2 * 0.8)
    a = 2 * math.pi * j / TC
    groove = 1 - 0.35 * math.exp(-((math.sin(a) - 1) ** 2) * 8) * (math.cos(a) ** 2 < 0.2)
    return tuple(c + side * w * math.cos(a) + up * th * math.sin(a) * groove)


grid(TS, TC, tongue_pos, lambda i, j: (j / TC, atlas_v("tongue", i / TS)))
# cap the tongue tip
tip = add_v(tuple(tongue_centre(1.0)), (0.5, atlas_v("tongue", 1.0)))
last = len(verts) - 2 - TC
for j in range(TC):
    faces.append((last + j, last + j + 1, tip))

# ---------------------------------------------------------------- normals
V = np.array(verts); F = np.array([f for f in faces])
N = np.zeros_like(V)
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
for k in range(3):
    np.add.at(N, F[:, k], fn)
# weld normals of coincident positions (seams)
key = {}
for idx, p in enumerate(np.round(V, 3)):
    key.setdefault(tuple(p), []).append(idx)
for ids in key.values():
    if len(ids) > 1:
        s = N[ids].sum(0); N[ids] = s
N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)

with open(os.path.join(OUT, "SM_ChochinObake.mtl"), "w") as f:
    f.write("newmtl M_ChochinObake\nKd 1 1 1\nmap_Kd T_ChochinObake_D.png\n")
with open(os.path.join(OUT, "SM_ChochinObake.obj"), "w") as f:
    f.write("# Chochin-obake - Yumegatari. cm, Z-up, face +X, pivot top of hook\n")
    f.write("o SM_ChochinObake\n")
    for p in V: f.write("v %.4f %.4f %.4f\n" % tuple(p))
    for t in uvs: f.write("vt %.5f %.5f\n" % t)
    for n in N: f.write("vn %.4f %.4f %.4f\n" % tuple(n))
    f.write("usemtl Lantern\ns 1\n")
    for a, b, c in F:
        f.write("f %d/%d/%d %d/%d/%d %d/%d/%d\n" % (a+1, a+1, a+1, b+1, b+1, b+1, c+1, c+1, c+1))
print("verts", len(V), "tris", len(F))

# ---------------------------------------------------------------- textures
D = Image.new("RGB", (S, S)); E = Image.new("L", (S, S), 0)

# paper region (rows 0..1023)
PW, PH = S, 1024
noise = rng.normal(0, 1, (PH, PW)).astype(np.float32)
fib = Image.fromarray(((noise * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).filter(
    ImageFilter.GaussianBlur((6, 0.6)))
fib = np.asarray(fib, np.float32) / 255.0
yy = np.linspace(0, 1, PH)[:, None]                       # 0 top of body .. 1 bottom
base = np.array([236, 210, 160], np.float32)
paper = base[None, None, :] * (0.93 + 0.12 * fib[..., None])
edge = np.minimum(yy, 1 - yy)                             # darker towards caps (soot)
paper *= (0.75 + 0.25 * np.clip(edge * 8, 0, 1))[..., None]
# rib lines
rib = 0.5 + 0.5 * np.cos(2 * np.pi * NRIB * yy)
paper *= (1 - 0.22 * (rib ** 18))[..., None]
# vertical paper panel seams
xx = np.linspace(0, 1, PW)[None, :]
seam = (np.abs(((xx * 12) % 1) - 0.5) < 0.004)
paper *= np.where(seam[..., None], 0.88, 1.0)
emis_paper = (0.55 + 0.45 * np.clip(edge * 6, 0, 1)) * (1 - 0.25 * rib ** 18) * (0.9 + 0.1 * fib)

pimg = Image.fromarray(paper.clip(0, 255).astype(np.uint8))
pemi = Image.fromarray((emis_paper * 255).clip(0, 255).astype(np.uint8))
dp, de = ImageDraw.Draw(pimg), ImageDraw.Draw(pemi)
cx = PW // 2


def jag(cx, cy, w, h, n, amp, top=True):
    """jagged torn-paper arc points"""
    pts = []
    for k in range(n + 1):
        t = k / n
        x = cx - w / 2 + w * t
        y = cy + (-1 if top else 1) * h * math.sin(math.pi * t)
        if 0 < k < n:
            y += (amp if k % 2 else -amp) * (0.6 + 0.4 * rng.random())
        pts.append((x, y))
    return pts


# body v: row 0 = top. mouth at MOUTH_T from the bottom, eye higher
mouth_y = int(PH * (1 - MOUTH_T))
eye_y = int(PH * 0.36)

# torn mouth: upper lip arcs up a little, lower lip sags (wide grin)
upper = jag(cx, mouth_y - 10, 760, 40, 26, 14, top=True)
lower = jag(cx, mouth_y - 10, 760, 150, 26, 18, top=False)
mouth = upper + lower[::-1]
dp.polygon(mouth, fill=(40, 6, 4))
de.polygon(mouth, fill=255)                               # fire inside glows hard
inner = [(x, y + (8 if i < len(upper) else -8)) for i, (x, y) in enumerate(mouth)]
dp.polygon([(cx + (x - cx) * 0.82, mouth_y - 10 + (y - mouth_y + 10) * 0.7) for x, y in mouth],
           fill=(170, 40, 10))
# torn paper lip edges (ink)
dp.line(upper, fill=(25, 15, 10), width=9, joint="curve")
dp.line(lower, fill=(25, 15, 10), width=9, joint="curve")
# a few fangs on the upper lip
for k in range(3, 24, 3):
    x, y = upper[k]
    tri = [(x - 14, y + 2), (x + 14, y + 2), (x, y + 46)]
    dp.polygon(tri, fill=(235, 225, 195)); de.polygon(tri, fill=60)

# single great eye (hitotsume)
EW, EH = 300, 175
eye_box = [cx - EW, eye_y - EH, cx + EW, eye_y + EH]
lid = jag(cx, eye_y, 2 * EW, EH, 18, 10, True) + jag(cx, eye_y, 2 * EW, EH * 0.85, 18, 8, False)[::-1]
dp.polygon(lid, fill=(250, 244, 225)); de.polygon(lid, fill=200)
# veins
for _ in range(16):
    a = rng.uniform(0, 2 * math.pi)
    x0, y0 = cx + math.cos(a) * EW * 0.95, eye_y + math.sin(a) * EH * 0.8
    pts = [(x0, y0)]
    for s in range(6):
        x0 += (cx - x0) * 0.16 + rng.normal(0, 9); y0 += (eye_y - y0) * 0.16 + rng.normal(0, 7)
        pts.append((x0, y0))
    dp.line(pts, fill=(200, 30, 25), width=3)
IR = 120
dp.ellipse([cx - IR, eye_y - IR, cx + IR, eye_y + IR], fill=(230, 150, 20))
de.ellipse([cx - IR, eye_y - IR, cx + IR, eye_y + IR], fill=255)
dp.ellipse([cx - IR + 22, eye_y - IR + 22, cx + IR - 22, eye_y + IR - 22], fill=(250, 200, 40))
dp.ellipse([cx - 22, eye_y - 95, cx + 22, eye_y + 95], fill=(10, 5, 5))      # slit pupil
de.ellipse([cx - 22, eye_y - 95, cx + 22, eye_y + 95], fill=0)
dp.line(lid + [lid[0]], fill=(25, 15, 10), width=10, joint="curve")
# brows / lashes as brush strokes
for k in range(1, 18, 2):
    x, y = lid[k]
    dp.line([(x, y), (x + (x - cx) * 0.12, y - 38)], fill=(25, 15, 10), width=7)

# a crack/tear running up from the mouth corner
for side in (-1, 1):
    x, y = cx + side * 380, mouth_y - 10
    pts = [(x, y)]
    for s in range(7):
        x += side * rng.uniform(10, 30); y -= rng.uniform(25, 45); pts.append((x, y))
    dp.line(pts, fill=(30, 18, 12), width=5)
    de.line(pts, fill=230, width=5)

# kanji on the back (妖 = "bewitching / yokai"), brush red
try:
    font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 560)
    for bx in (0, PW):                                     # back straddles the u seam
        dp.text((bx, PH * 0.5), "妖", font=font, fill=(150, 25, 18), anchor="mm")
        de.text((bx, PH * 0.5), "妖", font=font, fill=40, anchor="mm")
except OSError:
    pass

D.paste(pimg, (0, 0)); E.paste(pemi, (0, 0))

# wood region rows 1024..1535: black lacquer with faint grain + red rim
wood = np.full((512, S, 3), (22, 16, 14), np.float32)
g = Image.fromarray((rng.random((512, S)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur((25, 1)))
wood *= (0.8 + 0.4 * np.asarray(g, np.float32)[..., None] / 255)
wood[:40] = (110, 20, 15); wood[-40:] = (110, 20, 15)
D.paste(Image.fromarray(wood.clip(0, 255).astype(np.uint8)), (0, 1024))

# tongue region rows 1536..2047: wet red-pink, darker groove + tip
tg = np.zeros((512, S, 3), np.float32)
u = np.linspace(0, 1, S)[None, :]; v = np.linspace(0, 1, 512)[:, None]
groove = np.exp(-((u - 0.25) ** 2) / 0.002)              # top-centre of the tube
tg[..., 0] = 205 - 60 * groove - 40 * v
tg[..., 1] = 55 - 25 * groove - 15 * v
tg[..., 2] = 70 - 25 * groove
spec = Image.fromarray((rng.random((512, S)) > 0.995).astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(2))
tg += np.asarray(spec, np.float32)[..., None] * 0.6
D.paste(Image.fromarray(tg.clip(0, 255).astype(np.uint8)), (0, 1536))
E.paste(Image.new("L", (S, 512), 25), (0, 1536))

D.save(os.path.join(OUT, "T_ChochinObake_D.png"))
E.save(os.path.join(OUT, "T_ChochinObake_E.png"))
print("textures written")
