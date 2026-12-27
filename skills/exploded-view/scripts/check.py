"""Run only on the generated script you have reviewed. No video export."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

spec = spec_from_file_location("film", Path(sys.argv[1]))
s = module_from_spec(spec)
spec.loader.exec_module(s)
if len(sys.argv) > 3:
    s.configure(int(sys.argv[3]), sys.argv[4])
s.setup()
assert (s.W, s.H, s.FPS, s.FRAME_COUNT) == (1920, 1080, 60, s.DURATION * 60)
assert s.CREDIT_START == round(1710 * s.SCALE)
for key, anchor, x, y, side in s.CALLOUTS:
    assert key in {part[0] for part in s.parts} and side in ("left", "right")
    assert len(s.NOTES[key]) == 4 and all(s.NOTES[key])
for n in range(s.MORPH_START):
    _, _, _, detail, _ = s.layout(n / (s.FPS * s.SCALE))
    if detail is not None:
        assert all(s.NOTES[s.parts[detail][0]])
    assert s.np.isfinite(s.proj).all()
    if n in (0, s.MORPH_START - 1):
        assert s.np.allclose(s.transforms, s.np.eye(4), atol=1e-5)
sheet = s.sk.Surface(1680, 6 * 315)
canvas = sheet.getCanvas()


def tile(j, img):
    assert img.shape == (s.RH, s.RW, 4) and img[:, :, :3].min() < 160
    averaged = img.reshape(360, 4, 640, 4, 4).mean(axis=(1, 3), dtype=s.np.float32).astype("u1")
    pic = s.sk.Image.fromarray(averaged, colorType=s.sk.ColorType.kRGBA_8888_ColorType)
    canvas.drawImageRect(
        pic,
        s.sk.Rect.MakeXYWH(j % 3 * 560, j // 3 * 315, 560, 315),
        s.sk.SamplingOptions(s.sk.FilterMode.kLinear),
    )


for j, n in enumerate([23, 107, 154, 202, 260, 349, 463, 683, 749, 817, 909, 982, 1044, 1551, 1629]):
    img = s.frame(round(n * s.SCALE))
    tile(j, img)
last = img
letters = s.credit_paths(s.CREDIT)
assert not s.credit_paths("  ")
assert s.credit_paths("Lin")
for n, img in enumerate(s.outro(last, letters), s.MORPH_START):
    if n in (round(1650 * s.SCALE), round(1688 * s.SCALE), s.CREDIT_START):
        tile({1650: 15, 1688: 16, 1710: 17}[round(n / s.SCALE)], img)
    if n == s.CREDIT_START:
        card = img.copy()
        assert s.np.array_equal(last, card) == (not letters)
    elif n > s.CREDIT_START:
        assert s.np.array_equal(img, card)
assert n + 1 == s.FRAME_COUNT
sheet.makeImageSnapshot().save(sys.argv[2], s.sk.kPNG)
print(f"{s.title}: {len(s.parts)} groups, 18 samples, {s.FRAME_COUNT - s.CREDIT_START}-frame hold. No movie exported.")
