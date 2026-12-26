"""Deterministic frame compositor. The web preview mirrors this math."""

import math
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont

from app.motion.schemas import Clip, Cutout, Keyframe, Reel

Source = Callable[[Clip, int], Image.Image | None]
REST = Keyframe(at=0)
CJK = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")


@lru_cache(maxsize=8)
def typeface(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    if CJK.exists():
        return ImageFont.truetype(CJK, size)
    return ImageFont.load_default(size)


def noise(seed: int, i: int) -> float:
    n = (seed * 374761393 + i * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFFFF) / 4294967296


def eased(kind: str, t: float) -> float:
    match kind:
        case "in":
            return t * t
        case "out":
            return 1 - (1 - t) ** 2
        case "in_out":
            return t * t * (3 - 2 * t)
        case "hold":
            return 0
        case _:
            return t


def sample(keys: list[Keyframe], at: int) -> Keyframe:
    if not keys:
        return REST
    if at <= keys[0].at:
        return keys[0]
    for a, b in zip(keys, keys[1:], strict=False):
        if at < b.at:
            t = eased(a.ease, (at - a.at) / (b.at - a.at))
            return Keyframe(
                at=at,
                **{
                    f: getattr(a, f) + (getattr(b, f) - getattr(a, f)) * t
                    for f in ("x", "y", "scale", "rotation", "opacity")
                },
            )
    return keys[-1]


def envelope(clip: Clip, at: int) -> float:
    level = 1.0
    if clip.fade_in:
        level = min(level, at / clip.fade_in)
    if clip.fade_out:
        level = min(level, (clip.length - at) / clip.fade_out)
    return max(0.0, min(1.0, level))


def duration(reel: Reel) -> int:
    tracks = [t for t in reel.tracks if not t.hidden and t.clips]
    ends = [c.start + c.length for t in tracks for c in t.clips]
    # Sound alone does not shorten the planned shots.
    if all(t.kind in ("dialogue", "sound", "music") for t in tracks):
        ends.append(sum(shot.duration for shot in reel.shots))
    return max(ends, default=0)


def lift(art: Image.Image, cut: Cutout) -> Image.Image:
    """Keep only a feathered ellipse of the artwork."""
    small = Image.new("L", (256, 256))
    x0, y0, x1, y1 = (
        cut.x * 256, cut.y * 256, (cut.x + cut.w) * 256, (cut.y + cut.h) * 256,
    )  # fmt: skip
    soft = cut.feather * min(x1 - x0, y1 - y0) / 4
    ImageDraw.Draw(small).ellipse(
        [x0 + soft, y0 + soft, x1 - soft, y1 - soft], fill=255
    )
    mask = small.filter(ImageFilter.GaussianBlur(soft)).resize(art.size)
    layer = art.convert("RGBA")
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    return layer


def place(
    canvas: Image.Image,
    art: Image.Image,
    k: Keyframe,
    camera: Keyframe,
    depth: float,
    alpha: float,
    pivot: tuple[float, float] = (0.5, 0.5),
) -> None:
    w, h = canvas.size
    zoom = max(0.05, 1 + (camera.scale - 1) * depth)
    fit = min(w / art.width, h / art.height)
    size = fit * k.scale * zoom
    ax, ay = art.width * pivot[0], art.height * pivot[1]
    if size * max(art.width, art.height) < 1 or alpha <= 0:
        return
    turn = math.radians(camera.rotation * depth)
    px = ((k.x - camera.x * depth) * w + (ax - art.width / 2) * fit) * zoom
    py = ((k.y - camera.y * depth) * h + (ay - art.height / 2) * fit) * zoom
    cx = w / 2 + px * math.cos(turn) - py * math.sin(turn)
    cy = h / 2 + px * math.sin(turn) + py * math.cos(turn)
    angle = math.radians(k.rotation) + turn
    c, s = math.cos(angle) / size, math.sin(angle) / size
    layer = art.transform(
        (w, h),
        Image.Transform.AFFINE,
        (
            c,
            s,
            ax - cx * c - cy * s,
            -s,
            c,
            ay + cx * s - cy * c,
        ),
        Image.Resampling.BICUBIC,
    )
    if alpha < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    canvas.alpha_composite(layer)


def effect(
    canvas: Image.Image, clip: Clip, at: int, k: Keyframe, alpha: float
) -> Image.Image:
    w, h = canvas.size
    kind, power = clip.effect, clip.intensity * alpha
    if power <= 0:
        return canvas
    if kind == "motion_blur":
        blur = max(1, int(power * w * 0.02))
        out = Image.new("RGBA", (w, h))
        for n, i in enumerate((-2, -1, 0, 1, 2)):
            out = Image.blend(
                out, ImageChops.offset(canvas, i * blur // 2, 0), 1 / (n + 1)
            )
        return out
    beat = at // 83
    cx, cy = w * (0.5 + k.x), h * (0.5 + k.y)
    seed = clip.id.int % 1000003
    ink = ImageColor.getrgb(clip.color)[:3]
    layer = Image.new("RGBA", (w, h), (*ink, 0))
    pen = ImageDraw.Draw(layer)
    reach = math.hypot(w, h)
    if kind in ("speed_lines", "impact"):
        for i in range(int(30 + power * 90)):
            a = noise(seed + beat, i) * math.tau
            inner = reach * (0.2 + 0.2 * noise(seed + beat, i + 500)) * k.scale
            wide = 0.004 + 0.012 * noise(seed + beat, i + 900) * power
            pen.polygon(
                [
                    (cx + math.cos(a) * inner, cy + math.sin(a) * inner),
                    (cx + math.cos(a - wide) * reach, cy + math.sin(a - wide) * reach),
                    (cx + math.cos(a + wide) * reach, cy + math.sin(a + wide) * reach),
                ],
                fill=(*ink, int(230 * alpha)),
            )
        if kind == "impact" and at < 120:
            flash = ImageChops.invert(canvas.convert("RGB")).convert("RGBA")
            canvas = Image.blend(canvas, flash, min(1, 0.6 + power * 0.4))
    elif kind in ("glow", "energy", "light"):
        pulse = 1.0 + 0.12 * math.sin(at / 90) if kind == "energy" else 1.0
        radius = reach * (0.5 if kind == "light" else 0.28) * k.scale * pulse
        mask = Image.radial_gradient("L").resize((max(2, int(radius * 2)),) * 2)
        mask = mask.point(lambda v: int(max(0, 1 - v / 181) ** 2 * 255 * power))
        spot = Image.new("RGBA", mask.size, (*ink, 255))
        spot.putalpha(mask)
        layer.paste(spot, (int(cx - radius), int(cy - radius)))
        if kind == "energy":
            pen = ImageDraw.Draw(layer)
            for i in range(int(6 + power * 14)):
                a = noise(seed + beat, i) * math.tau
                r0, r1 = (
                    radius * 0.35,
                    radius * (0.6 + 0.5 * noise(seed + beat, i + 50)),
                )
                pen.line(
                    [
                        (cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                        (cx + math.cos(a + 0.2) * r1, cy + math.sin(a + 0.2) * r1),
                    ],
                    fill=(*ink, int(220 * alpha)),
                    width=max(1, w // 400),
                )
    elif kind == "lightning":
        x, y = float(cx), 0.0
        points = [(x, y)]
        for i in range(12):
            x += (noise(seed + beat, i) - 0.5) * w * 0.12
            y += h / 12
            points.append((x, y))
        pen.line(points, fill=(*ink, int(255 * alpha)), width=max(2, int(w * 0.006)))
    elif kind in ("rain", "wind"):
        for i in range(int(40 + power * 260)):
            speed = 0.9 + 0.6 * noise(seed, i)
            along = (noise(seed, i + 1000) + at / 1000 * speed) % 1
            across = noise(seed, i + 2000)
            if kind == "rain":
                x, y = across * w * 1.1, along * h * 1.1
                end = (x - w * 0.008, y + h * 0.05)
            else:
                x, y = along * w * 1.2 - w * 0.1, across * h
                end = (x + w * 0.09, y + math.sin(at / 300 + i) * h * 0.01)
            pen.line(
                [(x, y), end], fill=(*ink, int(130 * alpha)), width=max(1, w // 900)
            )
    elif kind in ("smoke", "dust", "sparks", "fire", "particles"):
        size = {"smoke": 0.07, "dust": 0.012, "sparks": 0.003, "fire": 0.03}.get(
            kind, 0.005
        )
        rise = {"smoke": 0.35, "fire": 0.4, "sparks": 0.6, "dust": 0.08}.get(kind, 0.2)
        for i in range(int(12 + power * (60 if kind == "smoke" else 150))):
            life = (noise(seed, i) + at / 1000 * (0.4 + noise(seed, i + 300))) % 1
            a = noise(seed, i + 600) * math.tau
            spread = (0.04 + life * 0.25) * k.scale
            x = cx + math.cos(a) * spread * w
            y = cy + math.sin(a) * spread * h * 0.5 - life * rise * h
            r = size * w * (0.4 + noise(seed, i + 800)) * (1 + life)
            level = (1 - life) * alpha * (0.35 if kind in ("smoke", "dust") else 0.9)
            pen.ellipse([x - r, y - r, x + r, y + r], fill=(*ink, int(255 * level)))
        if kind in ("smoke", "fire"):
            layer = layer.filter(ImageFilter.GaussianBlur(w * 0.012))
    canvas.alpha_composite(layer)
    return canvas


def shaken(reel: Reel, at: int, camera: Keyframe) -> Keyframe:
    dx = dy = 0.0
    for track in reel.tracks:
        if track.hidden:
            continue
        for c in track.clips:
            if c.effect == "shake" and c.start <= at < c.start + c.length:
                power = c.intensity * envelope(c, at - c.start) * 0.04
                seed = c.id.int % 1000003 + at // 42
                dx += (noise(seed, 1) - 0.5) * power
                dy += (noise(seed, 2) - 0.5) * power
    if not dx and not dy:
        return camera
    return camera.model_copy(update={"x": camera.x + dx, "y": camera.y + dy})


def caption(canvas: Image.Image, text: str, color: str, alpha: float, row: int) -> int:
    """Draw above the captions already placed and return the rows used."""
    w, h = canvas.size
    size = max(12, h // 22)
    font = typeface(size)
    pen = ImageDraw.Draw(canvas)
    lines: list[str] = []
    for part in text.splitlines():
        line = ""
        for word in part.split():
            trial = f"{line} {word}".strip()
            if line and pen.textlength(trial, font=font) > w * 0.84:
                lines.append(line)
                line = word
            else:
                line = trial
            # Scripts without spaces wrap between characters.
            while pen.textlength(line, font=font) > w * 0.84:
                cut = len(line) - 1
                while cut > 1 and pen.textlength(line[:cut], font=font) > w * 0.84:
                    cut -= 1
                lines.append(line[:cut])
                line = line[cut:]
        lines.append(line)
    lines = lines[-4:]
    layer = Image.new("RGBA", canvas.size)
    pen = ImageDraw.Draw(layer)
    for i, line in enumerate(reversed(lines)):
        pen.text(
            (w / 2, h * 0.93 - (row + i) * size * 1.25),
            line,
            font=font,
            anchor="ms",
            fill=(*ImageColor.getrgb(color)[:3], int(255 * alpha)),
            stroke_width=max(2, h // 240),
            stroke_fill=(0, 0, 0, int(230 * alpha)),
        )
    canvas.alpha_composite(layer)
    return len(lines)


def transition(canvas: Image.Image, reel: Reel, at: int) -> Image.Image:
    start = 0
    for i, shot in enumerate(reel.shots):
        if i and start <= at < start + 400 and shot.transition != "cut":
            t = (at - start) / 400
            ground = Image.new(
                "RGBA",
                canvas.size,
                "white" if shot.transition == "flash" else reel.background,
            )
            if shot.transition == "wipe":
                edge = int(canvas.width * t)
                canvas.paste(
                    ground.crop((edge, 0, canvas.width, canvas.height)), (edge, 0)
                )
                return canvas
            return Image.blend(ground, canvas, t)
        start += shot.duration
    return canvas


def frame(reel: Reel, at: int, size: tuple[int, int], source: Source) -> Image.Image:
    canvas = Image.new("RGBA", size, reel.background)
    camera = shaken(reel, at, sample(reel.camera, at))
    captions: list[tuple[Clip, float]] = []
    for track in reel.tracks:
        if track.hidden or track.kind in ("sound", "music"):
            continue
        for clip in track.clips:
            local = at - clip.start
            if not 0 <= local < clip.length:
                continue
            k = sample(clip.keys, local)
            alpha = k.opacity * envelope(clip, local)
            if track.kind == "dialogue":
                if clip.text.strip():
                    captions.append((clip, alpha))
            elif track.kind == "effect":
                canvas = effect(canvas, clip, local, k, alpha)
            else:
                art = source(clip, local)
                if art and clip.cutout:
                    cut = clip.cutout
                    at_center = (cut.x + cut.w / 2, cut.y + cut.h / 2)
                    place(
                        canvas, lift(art, cut), k, camera, clip.depth, alpha, at_center
                    )
                elif art:
                    place(canvas, art, k, camera, clip.depth, alpha)
    canvas = transition(canvas, reel, at)
    row = 0
    for clip, alpha in sorted(captions, key=lambda x: x[0].start, reverse=True):
        row += caption(canvas, clip.text, clip.color, alpha, row)
    return canvas


def asset_ids(reel: Reel) -> set[UUID]:
    return {
        c.asset_id for t in reel.tracks if not t.hidden for c in t.clips if c.asset_id
    }
