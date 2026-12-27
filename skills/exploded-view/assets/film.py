# /// script
# requires-python = ">=3.10,<3.15"
# dependencies = ["numpy", "moderngl>=5.10", "skia-python>=138", "scipy", "imageio-ffmpeg"]
# ///
"""EXPLODED VIEW | one-file procedural film.

运行方法（任选一种，推荐 Python 3.12）
    uv run film.py
或
    python -m pip install numpy moderngl skia-python scipy imageio-ffmpeg
    python film.py

运行时输入完整署名，回车跳过。也可直接指定，例如 uv run film.py --credit "林川"。
未指定署名且没有交互式终端时，默认不署名。
本文件不需要其他素材或项目文件。需要 OpenGL 3.3，Linux 无桌面环境需支持 EGL。
默认输出到脚本所在目录 film-1080p-时长s-语言.mp4。运行时会临时生成音轨，结束后自动清理。
30 / 45 / 60 s · --duration 45 --lang zh 或 --lang en · 1920 × 1080 / 60 fps / stereo. Conceptual dimensions, not a service drawing.
"""

import argparse
from pathlib import Path
from math import sin, cos, pi
import subprocess
import sys
import tempfile

import imageio_ffmpeg
import moderngl as gl
import numpy as np
import skia as sk
from scipy import signal
from scipy.interpolate import PchipInterpolator
from scipy.io import wavfile

W, H, FPS = 1920, 1080, 60
RW, RH = 2560, 1440
DEFAULT_DURATION = 30
DEFAULT_LANG = "zh"


def configure(seconds, lang):
    global DURATION, LANG, SCALE, FRAME_COUNT, CREDIT_START, MORPH_START, OUTPUT
    if seconds not in (30, 45, 60) or lang not in ("zh", "en"):
        raise ValueError("Use 30, 45 or 60 seconds and zh or en.")
    DURATION, LANG, SCALE = seconds, lang, seconds / 30
    FRAME_COUNT = seconds * FPS
    MORPH_START, CREDIT_START = round(1630 * SCALE), round(1710 * SCALE)
    OUTPUT = Path(__file__).resolve().with_name(f"film-1080p-{seconds}s-{lang}.mp4")


configure(DEFAULT_DURATION, DEFAULT_LANG)
CREDIT = None  # None 表示运行时询问。填入字符串可预设署名，空字符串关闭署名。



# 同一套系统字体用于三维铭文和画面标注。
def typeface(names, style=sk.FontStyle.Normal()):
    mgr = sk.FontMgr.RefDefault()
    for name in (*names, None):
        face = mgr.matchFamilyStyle(name, style)
        if face is not None:
            return face
    raise RuntimeError("No system font found. Install DejaVu Sans.")


sans_names = ("Nimbus Sans", "Arial", "Helvetica", "DejaVu Sans")
sans = typeface(sans_names)
bold = typeface(sans_names, sk.FontStyle.Bold())


mono = typeface(("DejaVu Sans Mono", "Consolas", "Menlo"))


atlas_pixels = np.zeros((4096, 4096), "u1")
atlas_surface = sk.Surface.MakeRasterDirect(sk.ImageInfo.MakeA8(4096, 4096), atlas_pixels)
rects = {}


def glyph(s, face):
    key = (s, face.uniqueID())
    if key not in rects:
        i = len(rects)
        x, y = i % 4 * 1024, i // 4 * 128
        font = sk.Font(face, 100)
        bounds = sk.Rect()
        font.measureText(s, bounds=bounds)
        assert y < 4096 and bounds.width() <= 1014
        atlas_surface.getCanvas().drawString(
            s,
            x + 5 - bounds.left(),
            y + 5 - bounds.top(),
            font,
            sk.Paint(AntiAlias=True, Color=sk.ColorWHITE),
        )
        rects[key] = (x + 4, y + 4, bounds.width() + 2, bounds.height() + 2)
    return rects[key]


def rot(a=0, b=0, c=0):
    a, b, c = np.radians([a, b, c])
    return (
        np.array([[cos(a), 0, sin(a)], [0, 1, 0], [-sin(a), 0, cos(a)]])
        @ np.array([[1, 0, 0], [0, cos(b), -sin(b)], [0, sin(b), cos(b)]])
        @ np.array([[cos(c), -sin(c), 0], [sin(c), cos(c), 0], [0, 0, 1]])
    )


I = rot()
top = rot(0, -90)
back = rot(180)
side = rot(90)

metal, mat_ink, optic, knurl = 0, 9, 10, 16
parts = []
meshes = []
indices = []
nv = 0


def part(name, offset, spin=(0, 0, 0), delay=0):
    global g
    g = len(parts)
    parts.append((name, np.array(offset, float), np.array(spin, float), delay))


def mesh(p, n, m, idx, uv=None):
    global nv
    p = np.reshape(p, (-1, 3))
    n = np.broadcast_to(np.reshape(n, (-1, 3)), p.shape)
    v = np.empty((len(p), 14), "f")
    v[:, :3] = p
    v[:, 3:6] = n
    v[:, 6:8] = m, g
    v[:, 8:10] = 0 if uv is None else np.reshape(uv, (-1, 2))
    v[:, 10] = len(meshes) + 1
    v[:, 11:14] = 0
    meshes.append(v)
    indices.append(np.asarray(idx, "i").ravel() + nv)
    nv += len(p)


def grid(p, n, m, uv=None):
    h, w = p.shape[:2]
    i = (np.arange(h - 1)[:, None] * w + np.arange(w - 1)).ravel()
    mesh(p, n, m, i[:, None] + [0, 1, w + 1, 0, w + 1, w], uv)


def engrave(p, s, h, face=sans, R=I, w=0, m=mat_ink):
    x, y, a, b = glyph(s, face)
    w = w or h * a / b
    corners = np.array([[-1, 1, 0], [1, 1, 0], [1, -1, 0], [-1, -1, 0]])
    uv = ([x, y] + (corners[:, :2] * [1, -1] + 1) * [a, b] / 2) / 4096
    mesh(corners * [w / 2, h / 2, 1] @ R.T + p, R[:, 2], m, [0, 1, 2, 0, 2, 3], uv)


def arc_text(s, r, z, h, start, step=4, flip=False):
    for j, ch in enumerate(s):
        a = start + (j - (len(s) - 1) / 2) * step
        if ch != " ":
            R = rot(0, 0, -a + (180 if flip else 0))
            engrave(
                rot(0, 0, -a) @ [0, r - (0.4 * h if ch == "." else 0), z],
                ch,
                0.17 * h if ch == "." else h,
                sans,
                R,
                h * (0.16 if ch == "." else 0.51 if ch in "1I" else 0.78),
            )


# A turned profile with independent normals at hard edges.
def lathe(center, profile, m, R=I, N=80):
    t = np.linspace(0, 2 * pi, N + 1)
    unit = np.stack([np.cos(t), np.sin(t), np.zeros_like(t)], 1)
    pr = np.array(profile)
    p = unit[None] * pr[:, 0, None, None] + pr[:, 1, None, None] * [0, 0, 1]
    n = unit[None] * pr[:, 2, None, None] + pr[:, 3, None, None] * [0, 0, 1]
    grid(p @ R.T + center, n @ R.T, m)
    data = meshes[-1][:, 11:].reshape(len(pr), N + 1, 3)
    data[:, :, 0] = t[None] / (2 * pi)
    data[:, :, 1] = np.arange(len(pr))[:, None]
    data[:, :, 2] = max(pr[:, 0])
    if m == optic:
        meshes[-1][:, 8:10] = p[:, :, :2].reshape(-1, 2) / max(pr[:, 0])


def cylinder(p, r, d, m, hole=0, b=0.15, R=I, N=None):
    b = min(b, (r - hole) / 3, d * 0.42)
    f = d / 2
    pr = [
        (hole + b if hole else 0, -f, 0, -1),
        (r - b, -f, 0, -1),
        (r, -f + b, 1, 0),
        (r, f - b, 1, 0),
        (r - b, f, 0, 1),
        (hole + b if hole else 0, f, 0, 1),
    ]
    if hole:
        pr.extend([(hole, f - b, -1, 0), (hole, -f + b, -1, 0), pr[0]])
    lathe(p, pr, m, R, N or (192 if r > 18 else 80 if r > 5 else 32 if r > 1 else 14))


def box(p, size, m, r=0.15, b=0.1, R=I):
    w, h, d = np.array(size) * 0.5
    r = min(w * 0.999, h * 0.999, r)
    b = min(r * 0.99, b, d * 0.9)
    a = np.concatenate(
        [np.linspace(i * pi / 2, (i + 1) * pi / 2, (10 if r > 2 else 5 if r > 0.21 else 2)) for i in range(4)]
    )
    u = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    c = np.repeat([[1, 1, 0], [-1, 1, 0], [-1, -1, 0], [1, -1, 0]], len(a) // 4, 0) * [w - r, h - r, 0]
    u = np.vstack((u, u[0]))
    c = np.vstack((c, c[0]))
    zero = u * 0
    edge = c + (r - b) * u
    ez = np.array([0, 0, 1])
    verts = np.array(
        [
            zero - d * ez,
            edge - d * ez,
            c + r * u - (d - b) * ez,
            c + r * u + (d - b) * ez,
            edge + d * ez,
            zero + d * ez,
        ]
    )
    normals = np.array([zero - ez, zero - ez, u, u, zero + ez, zero + ez])
    grid(verts @ R.T + p, normals @ R.T, m)
    data = meshes[-1][:, 11:].reshape(6, len(u), 3)
    data[:, :, 0] = np.linspace(0, 4, len(u))
    data[:, :, 1] = np.arange(6)[:, None]
    data[:, :, 2] = -max(w, h, d)


def screw(p, r=1, R=I):
    v = np.array(p)
    cylinder(v, r, 0.42, metal, b=0.1, R=R, N=20)
    for a in [16, 106]:
        box(v + R[:, 2] * 0.22, [r * 1.32, r * 0.25, 0.04], metal, 0.04, 0.01, R @ rot(0, 0, a))


closeups = {}


# BEGIN PRODUCT
# Chinese name, English name, Chinese function, English function.
PRODUCT_NAME = ("头戴式耳机", "Over-ear headphones")
NOTES = {
    "HEAD PAD": ("头梁软垫", "Head cushion", "分散头顶压力", "Spreads the load across the head"),
    "YOKE L": ("左耳罩支架", "Left yoke", "支撑耳罩并允许转动", "Supports the cup as it pivots"),
    "MAGNET L": ("左侧永磁体", "Left magnet", "为音圈提供稳定磁场", "Creates the field for the coil"),
    "BAFFLE L": ("左侧障板", "Left baffle", "隔开振膜前后的声波", "Separates front and rear waves"),
    "SPRING BAND": ("弹性头梁", "Spring band", "提供夹持力，让耳罩贴合", "Keeps the earcups in place"),
    "SLIDER R": ("右侧伸缩滑块", "Right slider", "调节耳罩佩戴高度", "Adjusts the height of the cup"),
    "GRILLE R": ("右侧网罩", "Right grille", "防护内部组件并允许通气", "Protects the driver and vents air"),
    "VOICE COIL R": ("右侧音圈", "Right voice coil", "在磁场中受力，带动振膜", "Drives the diaphragm in the field"),
    "LOCK RING R": ("右侧卡环", "Right lock ring", "将耳垫固定在障板上", "Secures the ear pad to the baffle"),
    "DIAPHRAGM R": ("右侧振膜", "Right diaphragm", "推动空气产生声波", "Moves air to produce sound"),
    "BASKET R": ("右侧单元支架", "Right driver frame", "定位振膜和磁路组件", "Aligns the diaphragm and magnet"),
    "PIVOT RF": ("右侧转轴", "Right pivot", "允许耳罩随头部轮廓倾斜", "Lets the cup tilt to fit the head"),
    "SLIDER L": ("左侧伸缩滑块", "Left slider", "调节耳罩佩戴高度", "Adjusts the height of the cup"),
    "BASKET L": ("左侧单元支架", "Left driver frame", "定位振膜和磁路组件", "Aligns the diaphragm and magnet"),
    "BAFFLE R": ("右侧障板", "Right baffle", "隔开振膜前后的声波", "Separates front and rear waves"),
}
# Part, local target, text x, rule y, side. Use None only for solid parts.
CALLOUTS = [
    ("HEAD PAD", (-53, 86, 0), 84, 224, "left"),
    ("YOKE L", (-93, -9, 0), 84, 393, "left"),
    ("MAGNET L", (-85, -35, 0), 84, 560, "left"),
    ("BAFFLE L", (-79, -83, 0), 340, 982, "left"),
    ("SPRING BAND", (54, 95, 0), 1836, 202, "right"),
    ("SLIDER R", None, 1836, 375, "right"),
    ("GRILLE R", (107, -29, 0), 1836, 546, "right"),
    ("VOICE COIL R", (83, -64, 0), 1570, 982, "right"),
]

def tube(path, r):
    pts = np.asarray(path, float)
    tangent = np.gradient(pts, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    a = np.eye(3)[np.argmin(np.max(abs(tangent), axis=0))]
    v = np.cross(tangent, a)
    v /= np.linalg.norm(v, axis=1)[:, None]
    t = np.linspace(0, 2 * pi, 13)[None, :, None]
    n = v[:, None, :] * np.cos(t) + np.cross(tangent, v)[:, None, :] * np.sin(t)
    grid(pts[:, None, :] + r * n, n, metal)


def build_product():
    for r, width, name, lift in [(94, 3.8, "SPRING BAND", 91), (86, 5.5, "HEAD PAD", 62)]:
        part(name, (0, lift, 0), delay=0.07 if r == 94 else 0.21)
        a = np.linspace(0, pi, 85)
        z = np.linspace(0, 2 * pi, 37)[None, :]
        radial = np.stack([np.cos(a), np.sin(a), a * 0], 1)[:, None, :]
        n = radial * np.cos(z)[:, :, None] + np.sin(z)[:, :, None] * [0, 0, 1]
        grid([0, 18, 0] + r * radial + n * [width, width, 15], n, metal)
    for s in (-1, 1):
        x = s * 93
        suffix = " L" if s < 0 else " R"
        part("SLIDER" + suffix, (s * 14, 59, 0), delay=0.18)
        box((x, 14, 0), (12, 17, 31), metal, 4, 1)
        for j in range(4):
            box((x + s * 6, 10 + j * 2.5, 0), (0.45, 0.55, 15), metal)
        for d in (-1, 1):
            end = suffix + ("F" if d > 0 else "B")
            part("RAIL" + end, (s * 9, 42, d * 15), delay=0.28)
            cylinder((x, 0, d * 9), 2.4, 20, metal, R=top)
            cylinder((x, 8, d * 9), 3, 2, metal, R=top)
        part("YOKE" + suffix, (s * 6, 17, 0), delay=0.34)
        box((x, -9, 0), (14, 7, 27), metal, 2)
        tube([[x, -52 + 43 * sin(t), 43 * cos(t)] for t in np.linspace(0, pi, 60)], 3)
        for d in (-1, 1):
            end = suffix + ("F" if d > 0 else "B")
            part("PIVOT" + end, (s * 8, 15, d * 19), delay=0.12)
            cylinder((x, -52, d * 42), 5, 9, metal, 2, R=side)
            part("PIN" + end, (s * 27, 15, d * 23), (0, 0, 0), 0.03)
            cylinder((x, -52, d * 42), 1.7, 10, metal, R=side)
            screw((x + s * 4.5, -52, d * 42), 2, rot(s * 90))

        def layer(name, station, delay, twist=0):
            part(name + suffix, (s * station, -42, 0), (0, s * twist, 0), delay)

        def ring(pos, r, depth, hole=0, mat=metal):
            cylinder((s * pos, -52, 0), r, depth, mat, hole, R=side, N=96)

        layer("EAR PAD", -38, 0.12)
        profile = [(30 + 10 * cos(t), 12 * sin(t), cos(t), sin(t)) for t in np.linspace(0, 2 * pi, 42)]
        lathe((s * 65, -52, 0), profile, metal, side, 120)
        layer("LOCK RING", -20, 0.22, 25)
        ring(77.5, 38, 1, 33)
        for j in range(6):
            R = side @ rot(0, 0, 60 * j)
            box([s * 77.5, -52, 0] + R @ [0, 38, 0], (7, 3, 1), metal, 0.4, 0.1, R)
        layer("BAFFLE", -3, 0.29)
        ring(79, 40, 2, 23)
        for j in range(18):
            R = side @ rot(0, 0, j * 20)
            box([s * 78, -52, 0] + R @ [0, 31, 0], (2, 9, 0.6), metal, 0.6, 0.12, R)
        layer("SUSPENSION", 13, 0.32)
        ring(80.6, 24, 1, 20)
        layer("DIAPHRAGM", 31, 0.37)
        p = [(12 * sin(t), -2 * cos(t), sin(t), -cos(t)) for t in np.linspace(0, pi / 2, 20)]
        p.extend([(20, 0.7, 0, -1), (21, 0.7, 0, -1)])
        lathe((s * 81, -52, 0), p, metal, rot(s * 90), 96)
        for r in (13, 15, 17, 19):
            ring(81 + (r - 12) * 0.0875, r, 0.14, r - 0.22)
        layer("VOICE COIL", 49, 0.41)
        ring(83, 12, 4, 11.5)
        for j in range(9):
            ring(81.3 + 0.4 * j, 12.4, 0.28, 12)
        layer("POLE PLATE", 64, 0.39)
        ring(83, 22, 1.5, 13)
        layer("MAGNET", 80, 0.35)
        ring(85.5, 21, 3.5, 13)
        layer("BACK IRON", 96, 0.31)
        ring(88, 22, 1.5)
        ring(85, 11, 5)
        layer("BASKET", 115, 0.26, 32)
        ring(84, 31, 8, 29)
        ring(89, 30, 1, 25)
        for j in range(12):
            R = side @ rot(0, 0, 30 * j)
            box([s * 89, -52, 0] + R @ [0, 23, 0], (3, 11, 1), metal, 0.4, 0.1, R)
        layer("DAMPER", 134, 0.2)
        ring(90, 32, 1, 7)
        layer("HOUSING", 157, 0.14)
        ring(96, 39, 16, 34)
        ring(103, 35, 2, 31)
        for j in range(4):
            R = side @ rot(0, 0, j * 90 + 45)
            pos = R @ [0, 36, 0]
            part(
                "BOLT" + str(j + 1) + suffix,
                (s * 172, -42 + pos[1] * 0.7, pos[2] * 0.7),
                (0, 180 * s, 0),
                0.03,
            )
            screw([s * 104, -52, 0] + pos, 1.75, rot(s * 90))
            cylinder([s * 101, -52, 0] + pos, 1, 6, metal, R=side)
        layer("BEZEL", 192, 0.08)
        ring(105, 36, 2, 32, knurl)
        layer("GRILLE", 218, 0)
        ring(107, 32, 3, 29)
        for z in range(-28, 29, 3):
            box((s * 107, -52, z), (1.5, 2 * np.sqrt(29**2 - z**2), 0.9), metal, 0.3, 0.1)
    global closeups
    labels = [p[0] for p in parts]
    closeups = {
        k: labels.index(name)
        for k, name in [
            (16, "LOCK RING R"),
            (22, "DIAPHRAGM R"),
            (30, "BASKET R"),
            (35, "PIVOT RF"),
            (63, "SLIDER L"),
            (64, "BASKET L"),
            (65, "BAFFLE R"),
        ]
    }
    return "OVER EAR", ("BAFFLE L", "GRILLE R", "VOICE COIL R"), None


# END PRODUCT


cuts = (
    0,
    2,
    4,
    6,
    8,
    11,
    12,
    13,
    16,
    18,
    20,
    22,
    23,
    25,
    26,
    28,
    30,
    32,
    34,
    35,
    36,
    39,
    51,
    53,
    55,
    57,
    60,
    63,
    64,
    65,
    66,
    68,
    71,
    72,
    75,
    77,
    79,
    81.5,
    85.5,
    90,
)


def ease(x, a=0, b=1):
    u = min(1, max(0, (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


VERT = r"""#version 330
in vec3 position, normal;
in vec2 id, tc;
in vec4 param;
out vec4 details;

uniform mat4 object[96], view;
out vec3 P,N,L;
out vec2 uv;
flat out ivec2 tag;
void main(){
    details=param;
    tag=ivec2(id);
    mat4 transform=object[tag.y];
    L=position;
    P=(transform*vec4(L,1.)).xyz;
    N=mat3(transform)*normal;
    uv=tc;
    gl_Position=view*vec4(P,1.);
}
"""

FRAG = r"""#version 330
in vec3 P,N,L;
in vec2 uv;
flat in ivec2 tag;
uniform vec3 eye;
uniform sampler2D typeAtlas;
uniform float time,density;
in vec4 details;
out vec4 frame;
const float PI=3.14159265;
float sat(float x){return clamp(x,0.,1.);}
float band(float x,float lo,float hi,float blur){return smoothstep(lo-blur,lo+blur,x)*(1.-smoothstep(hi-blur,hi+blur,x));}
float line(float x,float c,float w){return 1.-smoothstep(w,w+max(.0003,fwidth(x)),abs(x-c));}
vec3 studio(vec3 r,float b){
    float x=r.x,y=r.y,z=r.z;
    float top=band(y+.18*x,.45,.94,b)*smoothstep(-.6,.1,z);
    float left=band(x+.21*y,-1.2,-.84,b)*band(y,-.32,.82,b);
    float right=band(x-.1*y,.82,1.05,b*.75)*band(y,-.12,.6,b);
    float rim=band(z,-1.1,-.48,b)*band(y,-.05,.98,b);
    float soft=band(y,-.89,-.47,b)*(1.-smoothstep(-.6,.85,x));
    return vec3(.83,.91,1.)*(.19*soft+.86*right+1.12*rim)+
           vec3(1.,.985,.95)*(top+.86*left)+vec3(.085+.1*y);
}
vec3 lens(vec3 v,vec2 xy){
    float rad=length(xy),a=atan(xy.y,xy.x);
    vec2 q=xy+v.xy*.21;
    float r=length(q),w=fwidth(r);
    vec3 reflectDir=reflect(-v,normalize(vec3(.75*xy,1.)));
    vec3 light=studio(reflectDir,.092);
    vec3 c=vec3(.014,.025,.045)+vec3(.022,.07,.091)*(.5+.5*cos(r*29.+v.y*7.));
    float poly=cos(mod(atan(q.y,q.x)+.12,2.*PI/9.)-PI/9.)*r;
    float open=.36;
    c*=smoothstep(open-.01,open+.03,poly)*.9+.15;
    c+=vec3(.024,.082,.094)*band(poly,open,.605,.006)*(.55+.45*cos(9.*atan(q.y,q.x)-2.*r));
    for(int i=0;i<6;i++){
        float f=float(i);
        float d=length(xy+v.xy*(.42-.067*f));
        float ed=.43+.088*f;
        c+=vec3(.066,.17,.195)*line(d,ed,.002)*(.3+.7*abs(cos(a+.92*f)));
        c+=vec3(.11,.071,.033)*line(d,ed+.006,.001);
    }
    c+=vec3(.059,.095,.18)*light;
    float h=dot(xy,vec2(-.33,1.))-.18*v.x;
    c+=vec3(.097,.22,.23)*band(h,.46,.84,.042)*band(xy.x,-.8,.46,.081);
    c+=vec3(.32,.58,.58)*band(h,.49,.545,.015)*band(xy.x,-.74,-.13,.03);
    c+=vec3(.22,.055,.029)*band(h,-.75,-.67,.022)*smoothstep(-.5,.66,xy.x);
    for(int i=0;i<4;i++){
        float j=float(i);
        vec2 center=vec2(-.29,.32)*(1.-j*.52)+v.xy*(.16-j*.14);
        float d=length((xy-center)*vec2(.8,1.52));
        c+=mix(vec3(.47,.86,1.),vec3(.61,.19,.072),.29*j)*(.63-.135*j)*exp(-d*d*(80.+230.*j));
    }
    c*=.58+.42*band(rad,.0,.94,.05);
    return c;
}
// Ink on a UV isoline. Filter sub-pixel ridges as the lens turns away.
float pen(float x,float pos,float px){
    float d=max(.00001,length(vec2(dFdx(x),dFdy(x))));
    return 1.-smoothstep(-.44,.56,abs(x-pos)/d-.5*px*density);
}
float ruling(float u,float size){
    float d=max(.0001,length(vec2(dFdx(u),dFdy(u))));
    return (1.-smoothstep(.16,.46,d))*(1.-smoothstep(-.44,.55,abs(fract(u+.5)-.5)/d-.5*density*size));
}
void main(){
    int m=tag.x;
    if(m==10){
        vec3 v=normalize(eye-P), n=normalize(N);
        float f=pow(1.-abs(dot(v,n)),3.);
        vec2 xy=uv;
        vec3 c=lens(v,xy)+studio(reflect(-v,n),.11)*.15*f;
        c+=vec3(.11,.31,.39)*band(xy.y+.49*xy.x-.34*sin(time*5.),.38,.51,.043)*(1.-smoothstep(.05,.75,abs(xy.x)));
        frame=vec4(c,1.);
        return;
    }
    float width=details.w, u=details.y, v=details.z;
    float a=0.;
    float code=round(details.x);
    if(m==9){
        float glyph=texture(typeAtlas,uv).r;
        if(glyph<.17)discard;
        a=smoothstep(.1,.53,glyph);
        code=65535.;
    }else if(abs(width)>2.){
        a=max(pen(v,1.,1.12),pen(v,4.,1.12));
        if(width>0.){
            a=max(a,max(pen(v,5.,.95),pen(v,8.,.95)));
            if(m==16 && v>1.99 && v<3.01){
                a=max(a,ruling(u*(width>12.?144.:54.),.92)*.91);
            }
        }else if(v>=2. && v<=3.){
            a=max(a,pen(abs(fract(u)-.5),.447,.74)*.76);
        }
    }
    frame=vec4(mod(code,256.)/255.,floor(code/256.)/255.,a,0.);
}
"""

EDGES = r"""#version 330
in vec2 uv;
uniform sampler2D scene;
out vec4 final;
const vec3 paper=vec3(1.);
const vec3 ink=vec3(.038,.068,.094);
bool other(vec4 a,vec4 b){
    return a.rg!=b.rg && b.a==0. && b.rg!=vec2(1.) && a.rg!=vec2(1.);
}
void main(){
    ivec2 p=ivec2(gl_FragCoord.xy);
    p.y=textureSize(scene,0).y-1-p.y;
    vec4 c=texelFetch(scene,p,0);
    if(c.a>.5){
        final=c;
        return;
    }
    vec4 r=texelFetchOffset(scene,p,0,ivec2(1,0)),l=texelFetchOffset(scene,p,0,ivec2(-1,0));
    vec4 b=texelFetchOffset(scene,p,0,ivec2(0,-1)),t=texelFetchOffset(scene,p,0,ivec2(0,1));
    float stroke=c.b;
    if(other(c,r)||other(c,b)||other(c,l)||other(c,t)){
        stroke=max(stroke,c.rg==vec2(0.)?.95:.81);
    }
    final=vec4(mix(paper,ink,stroke),1.);
}
"""


def setup():
    w, h = RW, RH
    global ctx, main, post, objects, quad, fbo, screen, color, depth, atlas, ranges
    ctx = gl.create_standalone_context(**({"backend": "egl"} if sys.platform.startswith("linux") else {}))
    main = ctx.program(vertex_shader=VERT, fragment_shader=FRAG)
    post = ctx.program(
        vertex_shader="""#version 330
        out vec2 uv;
        void main(){
            uv=vec2(gl_VertexID==1?2.:0.,gl_VertexID==2?2.:0.);
            gl_Position=vec4(uv*2.-1.,0.,1.);
        }""",
        fragment_shader=EDGES,
    )
    build()
    vertices, index = np.concatenate(meshes), np.concatenate(indices)
    ranges = np.searchsorted(vertices[index, 7], np.arange(len(parts) + 1))
    objects = ctx.vertex_array(
        main,
        [(ctx.buffer(vertices), "3f 3f 2f 2f 4f", "position", "normal", "id", "tc", "param")],
        ctx.buffer(index),
    )
    quad = ctx.vertex_array(post, [])
    atlas = ctx.texture((4096, 4096), 1, atlas_pixels.tobytes())
    atlas.build_mipmaps()
    main["typeAtlas"] = 2
    main["density"] = w / 1920
    post["scene"] = 0
    color = ctx.texture((w, h), 4)
    color.filter = (gl.NEAREST, gl.NEAREST)
    depth = ctx.depth_renderbuffer((w, h))
    fbo = ctx.framebuffer([color], depth)
    screen = ctx.framebuffer([ctx.renderbuffer((w, h), 4)])


info = sk.ImageInfo.Make(RW, RH, sk.ColorType.kRGBA_8888_ColorType, sk.AlphaType.kOpaque_AlphaType)
eng = sans
chinese = sk.FontMgr.RefDefault().matchFamilyStyleCharacter("", sk.FontStyle.Normal(), ["zh-CN"], ord("件")) or sans
ink = 0x101A22
slate = 0x364550
red = 0xF54B19
paper = 0xFFFFFF
ash = 0x8B999E


def paint(col, a=1, w=0):
    p = sk.Paint(AntiAlias=True, Color=col | 0xFF000000)
    p.setAlphaf(float(min(1, max(0, a))))
    if w:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(w)
    return p


def text(s, x, y, size, face=eng, color=ink, a=1, tracking=0, align=0):
    font = sk.Font(face, size)
    font.setSubpixel(True)
    font.setHinting(sk.FontHinting.kNone)
    p = paint(color, a)
    if tracking:
        widths = [font.measureText(ch) for ch in s]
        x -= align * (sum(widths) + tracking * (len(s) - 1))
        for ch, width in zip(s, widths):
            canvas.drawString(ch, x, y, font, p)
            x += width + tracking
    else:
        canvas.drawString(s, x - align * font.measureText(s), y, font, p)


def line(p, q, col=slate, a=1, w=1.2):
    canvas.drawLine(*p, *q, paint(col, a, w))


def path(ps, col, a=1, w=1.2, dash=None):
    pen = paint(col, a, w)
    if dash:
        pen.setPathEffect(sk.DashPathEffect.Make(dash, 0.0))
    v = sk.Path()
    v.addPoly([sk.Point(*p) for p in ps], False)
    canvas.drawPath(v, pen)


def dot(c, r, col=red, a=1, w=0):
    canvas.drawCircle(*c, r, paint(col, a, w))


def cross(x, y, s, col=ink, a=1, w=1.2):
    line((x - s, y), (x + s, y), col, a, w)
    line((x, y - s), (x, y + s), col, a, w)


def project(xyz, i=None):
    pts = np.array(xyz)
    q = np.atleast_2d(pts)
    m = proj if i is None else proj @ transforms[i]
    clip = q @ m[:, :3].T + m[:, 3]
    screen = clip[:, :2] / clip[:, 3, None] * [960, -540] + [960, 540]
    return screen[0] if pts.ndim == 1 else screen


def target(x, y, a):
    dot((x, y), 8, paper, a * 0.94, 1.45)
    dot((x, y), 4, red, a)


def window(t, start, end, ramp=0.25):
    return ease(t, start, start + ramp) * (1.0 - ease(t, end - ramp, end))


def leader(anchor, corner, end, a):
    old = np.array(anchor)
    for j, point in enumerate([corner, end]):
        dest = np.array(point)
        path([old, old + (dest - old) * min(1, max(0, 2 * a - j))], slate, a, 1.22)
        old = dest
    target(*anchor, a)


def note(key):
    zh, en, cn_func, en_func = NOTES[key]
    return (zh, cn_func) if LANG == "zh" else (en, en_func)


def label(text_value, x, y, size, width, a, align=0, color=ink):
    face = chinese if LANG == "zh" else sans
    if LANG == "zh" and not face.unicharToGlyph(ord("件")):
        raise ValueError("请安装简体中文字体，如 Noto Sans CJK SC，或选择 --lang en")
    measured = sk.Font(face, size).measureText(text_value)
    text(text_value, x, y, size * min(1, width / max(1, measured)), face, color, a, 0, align)


def indexmark(n, name, a):
    x, y = 81, 78
    line((x, y - 8), (x + 18, y - 8), red, a, 2.2)
    text(n, x + 32, y, 22, mono, ink, a, 1.0)
    label(name, x + 95, y, 27, 680, a)


def build():
    global title, features, measure, centers, bounds
    title, names, measure = build_product()
    labels = [item[0] for item in parts]
    assert 3 <= len(parts) <= 96 and len(set(labels)) == len(parts)
    assert len(set(names)) == 3 and len(names) == 3
    features = [labels.index(name) for name in names]
    # 每个部件在自身装配位置建模，旋转中心和取景范围由几何体计算。
    vertices = np.concatenate(meshes)
    assert np.isfinite(vertices).all()
    bounds = []
    for i, (_, _, _, delay) in enumerate(parts):
        pts = vertices[vertices[:, 7] == i, :3]
        assert len(pts) > 0 and 0 <= delay < 0.8
        lo, hi = pts.min(0), pts.max(0)
        bounds.append(np.array(np.meshgrid(*zip(lo, hi))).reshape(3, -1).T)
    bounds = np.asarray(bounds)
    centers = bounds.mean(axis=1)


# 12–17.67 秒在同一条轨迹上从局部拉远，随后进入高速环绕。
track = np.array(
    [
        [12, 59, 29, 32, 2.85],
        [12.5, 40, 13, 8, 2.22],
        [13.05, 24, 18, -5, 1.18],
        [13.54, 19, 18, -3, 1.0],
        [14.92, 10, 12, 2, 1.03],
        [16.25, 2, 8, 6, 1.04],
        [16.78, -9, 6, 8, 1.01],
        [17, -16, 9, 12, 1],
        [17.33, -42, 28, 5, 1],
        [53 / 3, -76, 12, -9, 1],
    ]
)
glide = PchipInterpolator(track[:, 0], track[:, 1:])


def shot(t):
    beat = 3 * t
    j = int(np.searchsorted(cuts, beat + 1e-8, side="right")) - 1
    k = cuts[j]
    u = (beat - k) / (cuts[j + 1] - k)
    v = 0.16 * u + 0.84 * ease(u)
    a, zoom, detail = 0, 1, None
    if k == 0:
        q = 1 - (1 - u) ** 3
        yaw, pitch, roll, zoom = -42 + 64 * q, 21 - 8 * q, 31 - 36 * q, 3.5 - 2.5 * q
    elif k == 2:
        yaw, pitch, roll = 22 + 311 * v, 13 + 18 * sin(pi * u), -5 + 15 * sin(pi * u)
    elif k == 4:
        yaw, pitch, roll = -27 * (1 - ease(u, 0, 0.45)), 13 * (1 - ease(u, 0, 0.45)), 0
        zoom = 0.91
    elif k in (6, 18, 32, 57, 75):
        a = ease(u, 0, 0.78)
        direction = 1 if k in (6, 32, 75) else -1
        yaw, pitch, roll = direction * (76 * v), 19 * v, (-12 if k == 6 else 25) * v
        if k in (18, 57):
            zoom = 1 + 0.62 * sin(pi * u)
    elif k in (8, 20, 26, 60, 68, 72):
        a = 0 if k == 72 else 1
        yaw, pitch, roll = (
            {8: 76, 20: -76, 26: 148, 60: -75, 68: 33, 72: 29}[k] + (360 if k in (8, 60, 72) else 158) * v,
            19 - 41 * sin(pi * u),
            -12 + 17 * sin(2 * pi * u),
        )
        if k == 60:
            a = 1 - ease(u, 0.62, 0.98)
    elif k in (13, 28, 53, 71, 79):
        a = 1 - ease(u, 0.025 if k == 79 else 0.18, 0.61 if k == 79 else 0.91)
        q = 1 - (1 - u) ** 3
        yaw, pitch, roll = (-76 if k in (53, 79) else 80) * (1 - q) + 24 * q, 12 + 3 * q, -9 * (1 - q)
    elif k in (36, 39, 51):
        yaw, pitch, roll, zoom = glide(t)
        zoom *= 1 - 0.10 * window(t, 12.5, 17.5, 0.60)
        a = 1
    elif k == 77:
        a = 1
        yaw, pitch, roll = 76 + 208 * v, 19 - 7 * v, 25 - 34 * v
    else:
        # 每一个特写对应物品自身的部件，不使用固定的网格序号。
        slot = {
            11: 1,
            12: 0,
            16: 0,
            22: 2,
            23: 2,
            25: 1,
            30: 2,
            34: 1,
            35: 2,
            55: 0,
            63: 0,
            64: 2,
            65: 1,
            66: 1,
        }[k]
        detail = closeups.get(k, features[slot])
        yaw, pitch, roll = (-1 if k % 2 else 1) * (-62 + 112 * v), 24 - 37 * v, 36 - 84 * v
        zoom = (1.04 + 0.62 * v) if k % 2 else (1.72 - 0.65 * v)
        if k == 23:
            yaw, pitch, roll, zoom = 58, 12, 90 * v, 1.04
    return k, u, yaw, pitch, roll, a, zoom, detail


def layout(t):
    global proj, transforms
    k, u, yaw, pitch, roll, a, zoom, detail = shot(t)
    transforms = np.repeat(np.eye(4)[None], 96, axis=0)
    for i, (_, offset, spin, delay) in enumerate(parts):
        q = ease(a, delay, 1)
        turn = rot(*(q * spin))
        transforms[i, :3, :3] = turn
        transforms[i, :3, 3] = centers[i] + q * offset - turn @ centers[i]
    # 从相机方向计算每组八个角点的透视范围，微距段才允许主动裁切。
    m = transforms[: len(parts)]
    cloud = bounds @ m[:, :3, :3].transpose(0, 2, 1) + m[:, None, :3, 3]
    if detail is not None:
        cloud = cloud[detail]
    R = rot(yaw, -pitch, roll)
    pts = cloud.reshape(-1, 3) @ R
    center = (pts.min(0) + pts.max(0)) / 2
    pts -= center
    f = 4.65
    fit = np.maximum(np.abs(pts[:, 0]) * H / W, abs(pts[:, 1]))
    h = max(2 * fit / 0.80 + pts[:, 2] / f) / zoom
    h = max(h, pts[:, 2].max() / (f - 0.55))
    eye = R @ (center + [0, 0, f * h])
    view = np.eye(4)
    view[:3, :3] = R.T
    view[:3, 3] = -R.T @ eye
    near, far = max(0.05 * h, f * h - pts[:, 2].max() - 0.25 * h), f * h - pts[:, 2].min() + 0.25 * h
    proj = (
        np.array(
            [
                [2 * f * H / W, 0, 0, 0],
                [0, 2 * f, 0, 0],
                [0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)],
                [0, 0, -1, 0],
            ]
        )
        @ view
    )
    return k, u, a, detail, eye


def annotate(k, u, a, detail):
    alpha = window(u, -0.025, 1, 0.15)
    if k == 4:
        alpha = window(u, 0.41, 1, 0.14)
        indexmark("01", PRODUCT_NAME[LANG == "en"], alpha)
        if measure:
            xy = project(bounds.reshape(-1, 3))
            left, right = xy[:, 0].min(), xy[:, 0].max()
            y = xy[:, 1].max() + 57
            mid = (left + right) * 0.5
            if right - left > 250:
                for x, d in [(left, 1), (right, -1)]:
                    line((x, y), (mid - 90 * d, y), slate, alpha)
                    line((x, y - 24), (x, y + 9), slate, alpha)
                    line((x - 5, y + 5), (x + 5, y - 5), ink, alpha, 1.8)
                text(measure, mid, y + 8, 23, mono, ink, alpha, 1, 0.5)
    if detail is not None:
        heading, meaning = note(parts[detail][0])
        indexmark("%02d" % (detail + 1), heading, alpha)
        label(meaning, 176, 123, 25, 550, alpha, color=slate)
    if k == 39:
        alpha = window(u, 0.04, 0.94, 0.1)
        indexmark("02", "分解示意" if LANG == "zh" else "Exploded view", alpha)
        ids = {part[0]: i for i, part in enumerate(parts)}
        for key, point, x, y, side in CALLOUTS:
            i = ids[key]
            anchor = project(centers[i] if point is None else point, i)
            right = side == "right"
            end = x + (-385 if right else 385)
            line_y = y - 36 if y >= 900 else y + 56
            leader(anchor, (end, line_y), (x, line_y), alpha)
            heading, meaning = note(key)
            baseline = y + 4 if y >= 900 else y - 15
            label(heading, x, baseline, 34, 380, alpha, int(right))
            label(meaning, x, baseline + 42, 28, 380, alpha, int(right), slate)
    if k in (6, 13, 18, 28, 32, 53, 57, 71, 75, 79):
        for i in features:
            p = project(centers[i])
            end = project(centers[i], i)
            if np.linalg.norm(p - end) > 10:
                path([p, end], red, 0.70 * a, 1.20, [14, 6, 2, 6])
                cross(*end, 6, red, a)
    if k in (2, 8, 60, 72):
        angle = round((360 if k != 2 else 311) * (0.16 * u + 0.84 * ease(u)))
        text("%03d°" % angle, 1806, 955, 28, mono, ink, alpha, 1.2, 1)
        line((1650, 977), (1807, 977), slate, alpha)
        line((1650, 977), (1650 + 157 * u, 977), red, alpha, 2)


def frame(n):
    global canvas
    t = n / (FPS * SCALE)
    k, u, a, detail, eye = layout(t)
    main["view"].write(proj.T.astype("f").tobytes())
    main["eye"] = tuple(eye)
    main["object"].write(transforms.transpose(0, 2, 1).astype("f").tobytes())
    main["time"] = t
    fbo.use()
    ctx.enable(gl.DEPTH_TEST)
    fbo.clear(0, 0, 0, 0)
    atlas.use(2)
    if detail is None:
        objects.render()
    else:
        objects.render(first=int(ranges[detail]), vertices=int(ranges[detail + 1] - ranges[detail]))
    screen.use()
    ctx.disable(gl.DEPTH_TEST)
    color.use(0)
    quad.render(vertices=3)
    img = np.empty((RH, RW, 4), "u1")
    screen.read_into(img, components=4)
    surface = sk.Surface.MakeRasterDirect(info, img)
    canvas = surface.getCanvas()
    canvas.scale(RW / W, RH / H)
    annotate(k, u, a, detail)
    surface.flushAndSubmit()
    return img


def soundtrack(wav_path):
    sr = 48000
    rng = np.random.default_rng(6900)
    tau = 2 * np.pi
    song = np.zeros((sr * DURATION, 2))

    def clock(sec):
        return np.arange(round(sr * sec)) / sr

    def noise(t, lo, hi):
        sos = signal.butter(2, (lo, hi), "bandpass", fs=sr, output="sos")
        s = signal.sosfilt(sos, rng.normal(size=len(t)))
        return s / s.std()

    def add(start, x, pan=0):
        i = round(start * sr * SCALE)
        n = min(len(x), len(song) - i)
        p = (np.asarray(pan) + 1) * tau / 8
        song[i : i + n, 0] += (x * np.cos(p))[:n]
        song[i : i + n, 1] += (x * np.sin(p))[:n]

    def bell(at, hz, power, pan=0, length=1):
        t = clock(3 * length)
        for freq, amp, decay in [(1, 1, 0.56), (2.004, 0.25, 0.28), (3.01, 0.13, 0.16), (5.33, 0.049, 0.08)]:
            env = (1 - np.exp(-t / 0.004)) * np.exp(-t / (decay * length))
            add(at, power * amp * env * np.sin(tau * hz * freq * t), pan)

    def thud(at, power, hz=49):
        t = clock(1.4)
        s = np.sin(tau * (hz * t + 2.5 * (1.0 - np.exp(-60 * t))))
        add(at, power * (s + 0.28 * np.sin(hz * 2 * tau * t)) * np.exp(-5.4 * t) * (1 - np.exp(-350 * t)))

    def tick(at, power, pan, hz=2200):
        t = clock(0.087)
        sound = (noise(t, 1800, 10500) * 0.42 + np.sin(tau * hz * t) * 0.61) * np.exp(-315 * t)
        sound += np.sin(tau * hz * 0.43 * t) * np.exp(-118 * t) * 0.28
        add(at, power * sound, pan)

    def lock(at, power, pan=0):
        t = clock(0.14)
        hit = noise(t, 520, 4300) * np.exp(-135 * t) + 0.8 * np.sin(365 * t * tau) * np.exp(-98 * t)
        add(at, hit * power * 0.53, pan)
        tick(at + 0.012, power, pan, 2900)
        tick(at + 0.054, power * 0.46, pan, 1700)
        add(at + 0.084, hit * power * 0.25, -pan)

    def sweep(at, duration, power, direction=1):
        t = clock(duration * SCALE)
        u = t / (duration * SCALE)
        env = np.sin(u * np.pi) ** 2
        s = noise(t, 100, 650) * 0.65 + noise(t, 2100, 9700) * 0.12
        s += 0.16 * np.sin(tau * (327 * t + duration * SCALE * 134 * u * u))
        add(at, env * power * s, (u - 0.5) * direction * 1.83)

    def motor(at, duration, hz, power, pan):
        t = clock(duration * SCALE)
        u = t / (duration * SCALE)
        env = np.sin(u * np.pi) ** 0.76
        freq = hz * (0.75 + 0.45 * env)
        phase = tau * np.cumsum(freq) / sr
        x = np.sin(phase) + 0.35 * np.sin(phase * 2.013) + 0.46 * noise(t, hz * 0.62, hz * 1.32)
        add(at, power * env * x, pan)
        for u in np.linspace(0.08, 0.97, 9):
            tick(at + duration * u, power * rng.uniform(0.95, 1.6), pan, hz * 3)

    # The cut grid is shared with the optical and mechanical animation.

    def kick(at, level, hz):
        t = clock(0.39)
        phase = tau * (hz * t + 2.6 * (1 - np.exp(-58 * t)))
        tone = np.sin(phase) + 0.24 * np.sin(2 * phase)
        add(at, level * (tone * np.exp(-12 * t) + 0.19 * noise(t, 850, 4400) * np.exp(-162 * t)))

    def pulse(at, hz, level, pan=0):
        t = clock(0.26)
        phase = tau * hz * t
        shape = np.sin(phase + 0.56 * np.sin(phase * 2.005) * np.exp(-18 * t))
        env = (1 - np.exp(-t * 860)) * np.exp(-19 * t)
        add(at, level * env * shape, pan)

    def snap(at, level):
        t = clock(0.183)
        click = noise(t, 1000, 9700) * np.exp(-39 * t)
        add(at, level * (click * 0.7 + np.sin(191 * tau * t) * np.exp(-41 * t)))
        tick(at + 0.014, level * 0.46, -0.4, 5100)

    for j, start in enumerate(cuts[:-1]):
        if start >= 81.5 or start == 39:
            continue
        at = start / 3
        span = (cuts[j + 1] - start) / 3
        direction = (-1) ** j
        if span >= 0.5:
            sweep(at, span * 0.94, 0.052 if start not in [2, 8, 51, 72] else 0.089, direction)
        else:
            tick(at, 0.179, 0.3 * direction, 2400 + j * 28)
        if start in [0, 6, 16, 20, 23, 30, 36, 51, 53, 60, 66, 72, 77, 79]:
            thud(at, 0.31, 55 if start % 2 == 0 else 49)
        else:
            lock(at, 0.078, 0.39 * direction)
    for beat in [6, 11, 12, 18, 22, 23, 25, 26, 32, 34, 35, 51, 57, 63, 64, 65, 68, 75, 79]:
        motor(beat / 3, 0.22 if beat % 2 else 0.29, 610 + beat % 5 * 140, 0.027, -0.46 if beat % 2 else 0.41)
    for beat in [15.85, 29.72, 54.64, 62.88, 71.86, 80.5]:
        t = beat / 3
        lock(t - 0.013, 0.30)
        kick(t, 0.33, 55)
        for j in range(7):
            tick(t - 0.24 + j * 0.029, 0.081 + 0.012 * j, 0.83 - j * 0.21, 1500 + 470 * j)
    # Broken percussion, sub pulses and pitched glass, with breaks at the macro cuts.
    notes = [110, 164.814, 220, 329.63, 440, 493.88, 659.26, 880]
    for b in range(82):
        if 36 <= b < 51:
            continue
        root = [55, 55, 49, 61.735, 55, 41.2, 49, 55][(b // 8) % 8]
        if b not in (21, 22, 23, 24, 25, 66, 67):
            if b % 8 in (0, 3, 4, 6):
                kick(b / 3, 0.34, root)
            if b % 4 in (1, 3):
                snap(b / 3, 0.154)
            if b % 8 in (2, 5):
                kick((b + 0.5) / 3, 0.22, root)
            pulse((b + 0.25) / 3, root * 2, 0.166)
            pulse((b + 0.75) / 3, notes[(b * 7) % 6], 0.082, (-1) ** b * 0.48)
            for j in range(2 if b < 60 else 4):
                t = clock(0.054)
                add(
                    (b + j / (2 if b < 60 else 4)) / 3,
                    noise(t, 6300, 13700) * np.exp(-122 * t) * (0.069 if j == 1 else 0.031),
                    0.55 * (-1) ** j,
                )
        if b % 4 in (0, 3) or b in (21, 22, 23, 25, 66):
            bell(b / 3, notes[3 + (b * 3) % 5], 0.056, (-1) ** b * 0.42, 0.63)
    for at, pitch in [
        (0, 110),
        (4.9, 82.41),
        (8, 98),
        (11.7, 110),
        (15.9, 82.41),
        (20, 98),
        (23, 110),
        (25.3, 123.47),
        (28.5, 110),
    ]:
        t = clock(min(3.6, 30 - at) * SCALE)
        env = np.minimum(t / 0.08, 1) * np.minimum((t[-1] - t) / 0.62, 1)
        for pan in [-0.62, 0.62]:
            add(
                at,
                0.042 * (np.sin(tau * pitch * (1 + 0.002 * pan) * t) + np.sin(tau * pitch * 1.5 * t)) * env,
                pan,
            )
    # 让高频打击乐逐层退出，只留下半拍速的低频脉冲，再逐层回到原速。
    for b in range(36, 51):
        drive = 1 - window(b, 35, 51, 4.5)
        if b % 2 == 0:
            kick(b / 3, 0.13 + 0.14 * drive, 55 if b < 46 else 49)
        if drive > 0:
            pulse((b + 0.25) / 3, 110, 0.15 * drive)
            tick((b + 0.5) / 3, 0.07 * drive, -0.35 if b % 2 else 0.35)
            if b % 2:
                snap(b / 3, 0.12 * drive)
    sweep(12.51, 0.93, 0.064)
    sweep(12.92, 3.95, 0.022)
    for at, hz, pan in [
        (12.67, 440, -0.4),
        (13.33, 659.26, 0.35),
        (14.67, 329.63, 0.45),
        (15.67, 493.88, -0.35),
    ]:
        bell(at, hz, 0.069, pan, 1.95)
    sweep(16.18, 1.03, 0.073, -1)

    # 快门合拢、字形展开、定格。
    start, end = MORPH_START / (FPS * SCALE), CREDIT_START / (FPS * SCALE)
    sweep(start, 0.68, 0.055, -1)
    lock(start + 0.6, 0.155)
    sweep(start + 0.6, 0.66, 0.035)
    thud(end, 0.17, 55)
    bell(end, 440, 0.119, -0.25, 1.42)
    bell(end + 0.06, 659.26, 0.084, 0.24)
    bell(end + 0.115, 880, 0.047, 0.45)
    for channel in range(2):
        t = clock(1.27)
        ir = noise(t, 530, 7400) * np.exp(-t * 7.5) * (1 - np.exp(-t / 0.024))
        ir = ir / np.linalg.norm(ir)
        song[:, channel] += 0.20 * signal.fftconvolve(song[:, channel], ir)[: len(song)]
    t = clock(DURATION)
    song *= np.minimum(1, np.minimum(t / 0.008, (DURATION - t) / 0.42))[:, None]
    song = np.tanh(song * 1.88)
    song *= 0.82 / np.abs(song).max()
    assert np.isfinite(song).all() and song.shape == (sr * DURATION, 2)
    wavfile.write(str(wav_path), sr, np.int16(song * 32767))


def choose_credit():
    parser = argparse.ArgumentParser(description="渲染三维线稿拆解短片")
    parser.add_argument("--duration", type=int, choices=(30, 45, 60), help="总时长（秒）")
    parser.add_argument("--lang", choices=("zh", "en"), help="标注语言，zh 中文，en 英文")
    parser.add_argument("--credit", default=CREDIT, help="完整片尾文字，传空字符串可关闭署名")
    args = parser.parse_args()
    name = args.credit
    if sys.stdin is not None and sys.stdin.isatty():
        try:
            if args.duration is None:
                while True:
                    answer = input(f"时长 30 / 45 / 60 秒，回车选 {DEFAULT_DURATION} > ").strip()
                    if answer in ("", "30", "45", "60"):
                        args.duration = int(answer or DEFAULT_DURATION)
                        break
            if args.lang is None:
                while True:
                    answer = input(f"标注语言 zh 中文 / en English，回车选 {DEFAULT_LANG} > ").strip().lower()
                    if answer in ("", "zh", "en"):
                        args.lang = answer or DEFAULT_LANG
                        break
            if name is None:
                name = input("输入片尾署名，直接回车不署名 > ")
        except EOFError:
            pass
    configure(args.duration or DEFAULT_DURATION, args.lang or DEFAULT_LANG)
    return (name or "").strip()


def credit_paths(name):
    """在开始渲染前检查文字，按实际字形居中并给长名字预留页边距。"""
    letters = []
    cursor = 0
    bounds = sk.Rect()
    base = sk.Font(eng, 94)
    for ch in (name or "").strip():
        if ch.isspace():
            cursor += base.measureText(" ") + 13
            continue
        font = base
        if not font.unicharToGlyph(ord(ch)):
            face = sk.FontMgr.RefDefault().matchFamilyStyleCharacter(
                "", sk.FontStyle.Normal(), ["zh-CN"], ord(ch)
            )
            if face is None:
                raise ValueError(f"系统缺少可显示 {ch!r} 的字体，请安装相应字体后重试。")
            font = sk.Font(face, 94)
        glyph = font.getPath(font.unicharToGlyph(ord(ch)))
        if glyph is None or glyph.isEmpty():
            raise ValueError(f"字符 {ch!r} 没有可用的矢量轮廓，请换用常规文字。")
        glyph.offset(cursor, 0)
        bounds.join(glyph.computeTightBounds())
        letters.append(glyph)
        cursor += font.measureText(ch) + 13
    if letters:
        scale = min(1, W * 0.80 / bounds.width())
        center = sk.Matrix.MakeAll(
            scale, 0, -scale * bounds.centerX(), 0, scale, -scale * bounds.centerY(), 0, 0, 1
        )
        for glyph in letters:
            glyph.transform(center)
    return letters


def outro(last, letters):
    """有署名时从快门中线展开文字，留空时保留完整的产品画面。"""
    global canvas
    if not letters:
        for _ in range(MORPH_START, FRAME_COUNT):
            yield last
        return
    cx, cy = W / 2, H / 2
    rects = [letter.computeTightBounds() for letter in letters]
    half = max(r.right() for r in rects)
    cap = max(r.bottom() for r in rects)
    delays = [abs(r.centerX()) / half for r in rects]

    img = np.empty_like(last)
    surface = sk.Surface.MakeRasterDirect(info, img)
    canvas = surface.getCanvas()
    canvas.scale(RW / W, RH / H)
    duration = CREDIT_START - MORPH_START
    # 把帘幕扫过的轮廓逐列投射到边缘，保留镜片的蓝色和机身原来的比例。
    upper, lower = np.full((2, RW, 4), 255, "u1")
    prev = 0
    for i in range(duration + 1):
        t = i / duration
        img.fill(255)
        if i <= 36 * SCALE:
            gap = round(RH * 0.37 * (1 - ease(i, 0, 36 * SCALE)))
            edge = RH // 2 - gap
            if edge > prev:
                np.minimum(upper, last[prev:edge].min(axis=0), out=upper)
                np.minimum(lower, last[RH - edge : RH - prev].min(axis=0), out=lower)
            prev = edge
            img[edge : RH - edge] = last[edge : RH - edge]
            img[edge - 1] = upper
            img[RH - edge] = lower
        # 两道快门边线在中心交会，再作为字母的顶线和基线分开。
        height = ease(t, 0.46, 0.72)
        dist = gap * H / RH if i <= 36 * SCALE else height * cap
        guide = ease(t, 0, 0.06) * (1 - ease(t, 0.48, 0.78))
        d = (half + 54 + max(0, W * 0.30 - half) * (1 - ease(t, 0.28, 0.56))) * ease(t, 0, 0.19)
        for sign in (-1, 1):
            y = cy + sign * dist
            line((cx - d, y), (cx + d, y), slate, 0.48 * guide, 1.1)
            for side in (-1, 1):
                x = cx + side * d
                line((x - side * 22 * guide, y), (x, y), red, guide, 1.7)
                line((x, y), (x, y + sign * (11 if i > 36 * SCALE else -11)), red, guide, 1.2)
        if i > 36 * SCALE:
            for glyph, delay in zip(letters, delays):
                fill = ease(t, 0.66 + 0.12 * delay, 0.89 + 0.11 * delay)
                shape = sk.Path()
                glyph.transform(sk.Matrix.MakeAll(1, 0, cx, 0, height, cy, 0, 0, 1), shape)
                if fill < 1:
                    canvas.drawPath(shape, paint(ink, 1 - fill, 1.35))
                if fill > 0:
                    canvas.drawPath(shape, paint(ink, fill))
        surface.flushAndSubmit()
        yield img
    for _ in range(CREDIT_START + 1, FRAME_COUNT):
        yield img


def make_movie():
    letters = credit_paths(choose_credit())
    setup()
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as temp:
        audio = Path(temp) / "sound.wav"
        movie = Path(temp) / "film.mp4"
        soundtrack(audio)
        cmd = [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgba",
            "-video_size",
            f"{RW}x{RH}",
            "-framerate",
            str(FPS),
            "-i",
            "-",
            "-i",
            str(audio),
            "-vf",
            f"scale={W}:{H}:flags=lanczos:out_color_matrix=bt709",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "15",
            "-tune",
            "animation",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-threads",
            "4",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            str(movie),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            for n in range(MORPH_START):
                if n % FPS == 0:
                    print(f"Rendering {n} / {FRAME_COUNT}", flush=True)
                last = frame(n)
                encoder.stdin.write(last)
            for n, img in enumerate(outro(last, letters), MORPH_START):
                encoder.stdin.write(img)
            assert n + 1 == FRAME_COUNT
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("FFmpeg encoding failed.")
        movie.replace(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    make_movie()
