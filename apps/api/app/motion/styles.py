"""Visual language per comic tradition. Every generation starts from one of these."""

from dataclasses import asdict, dataclass

from app.motion.schemas import Reel


@dataclass(frozen=True, slots=True)
class StyleMode:
    label: str
    medium: str
    line: str
    color: str
    figures: str
    backgrounds: str
    composition: str
    motion: str
    avoid: str


MODES: dict[str, StyleMode] = {
    "manga": StyleMode(
        "Japanese manga",
        "Hand-inked black-and-white Japanese manga artwork",
        "G-pen line weight variation, cross-hatching, solid spotted blacks",
        "Black ink on white paper only; greys come from screentone dots, never colour",
        "Expressive manga faces and eyes, stylised hair masses, confident anatomy",
        "Inked manga backgrounds with perspective, thinning out in emotional beats",
        "Dramatic close-ups, strong negative space, speed lines for force",
        "Limited animation: held poses, snap between key poses, moving speed lines",
        "colour, photographic texture, 3D render, soft airbrush shading",
    ),
    "color_manga": StyleMode(
        "Full-colour manga",
        "Full-colour Japanese manga illustration",
        "Clean controlled ink linework over colour",
        "Restrained palette with two or three accents, cel shading with soft gradients",
        "Manga proportions, detailed eyes and hair highlights",
        "Detailed environments painted under the linework",
        "Comic panel composition with a clear focal character",
        "Smooth held poses with drifting light, hair and cloth",
        "photorealism, muddy palette, Western superhero anatomy",
    ),
    "manhwa": StyleMode(
        "Korean manhwa",
        "Full-colour Korean webtoon artwork",
        "Refined thin linework, often tinted rather than pure black",
        "Luminous digital colour, soft gradients, glowing rim light",
        "Elegant elongated proportions, modern fashion, polished faces",
        "Clean modern settings, simplified with atmospheric gradients",
        "Vertical-scroll awareness: tall framing, generous space above and below",
        "Slow vertical drifts and reveals, floating light particles",
        "screentone, heavy hatching, dense page grids, photorealism",
    ),
    "manhua": StyleMode(
        "Chinese manhua",
        "Full-colour Chinese manhua artwork",
        "Flowing brush-influenced contour lines",
        "Rich jewel tones, painterly rendering, luminous energy effects",
        "Graceful figures with intricate layered costume, hair ornaments and fabric",
        "Expansive landscapes and architecture with misty depth",
        "Sweeping diagonal compositions with flowing cloth and hair",
        "Flowing continuous motion led by sleeves, hair and energy trails",
        "screentone, school-manga simplification, photorealism",
    ),
    "anime": StyleMode(
        "Anime",
        "2D anime production cel with a painted background",
        "Thin uniform clean outlines suitable for animation",
        "Two-tone cel shading, crisp shadow edges, bloom and colour-graded light",
        "Consistent anime character design, expressive eyes, sculpted hair clumps",
        "Painted anime backgrounds with atmospheric perspective",
        "Cinematic widescreen staging and dynamic poses",
        "Anime timing on twos and threes: anticipation, smear, impact, settle",
        "photorealism, 3D CGI look, live action, plastic skin",
    ),
    "western": StyleMode(
        "Western comics",
        "Western comic-book artwork",
        "Bold brush-inked outlines with heavy feathered shadows",
        "Flat saturated colour with halftone dot texture",
        "Dramatic heroic anatomy, foreshortening, strong silhouettes",
        "Graphic architectural backgrounds with deep shadow shapes",
        "Graphic storytelling, low angles, extreme foreshortening",
        "Weighty motion between strong silhouettes, graphic impact bursts",
        "manga eyes, screentone manga style, soft airbrush, photorealism",
    ),
    "custom": StyleMode(
        "Custom", "Original illustrated artwork", "", "", "", "", "", "", "photography"
    ),
}


def language(reel: Reel, *, motion: bool) -> str:
    """The style contract sent ahead of the creator's own prompt."""
    mode = MODES[reel.style_mode]
    skip = {"label", "avoid"} | (set() if motion else {"motion"})
    lines = [
        f"{k.title()}: {v}." for k, v in asdict(mode).items() if v and k not in skip
    ]
    own = reel.direction.model_dump(exclude={"references"})
    lines += [f"Project {k}: {v}" for k, v in own.items() if v.strip()]
    return "\n".join(lines)
