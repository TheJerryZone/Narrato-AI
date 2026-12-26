"""Small built-in effects, synthesised with ffmpeg so they carry no licence."""

import io
import subprocess
import wave
from array import array
from functools import lru_cache

from app.core.errors import NotFoundError, ServiceUnavailableError

NOISE = "(2*random(0)-1)"
EFFECTS: dict[str, tuple[str, float, str, str]] = {
    "footsteps": (
        "Footsteps",
        3.3,
        f"exp(-28*mod(t,0.55))*(0.7*sin(2*PI*85*t)+0.8*{NOISE})",
        "lowpass=1100",
    ),
    "impact": (
        "Impact",
        0.9,
        f"exp(-8*t)*sin(2*PI*(58+70*exp(-20*t))*t)+0.5*exp(-45*t)*{NOISE}",
        "lowpass=3500",
    ),
    "sword": (
        "Sword clash",
        1.4,
        "exp(-4.5*t)*(0.35*sin(2*PI*2130*t)+0.3*sin(2*PI*3370*t)"
        f"+0.2*sin(2*PI*5120*t))+0.5*exp(-60*t)*{NOISE}",
        "highpass=700",
    ),
    "explosion": (
        "Explosion",
        3.5,
        f"exp(-1.5*t)*{NOISE}+0.35*exp(-2.2*t)*sin(2*PI*44*t)",
        "lowpass=380",
    ),
    "wind": (
        "Wind",
        8,
        f"{NOISE}*(0.55+0.3*sin(2*PI*0.25*t)+0.15*sin(2*PI*0.625*t))",
        "lowpass=520,highpass=90",
    ),
    "rain": (
        "Rain",
        8,
        f"0.5*{NOISE}+0.5*gt(random(1),0.9985)*{NOISE}",
        "highpass=1300,lowpass=9000",
    ),
    "magic": (
        "Magic shimmer",
        2.6,
        "exp(-1.5*t)*(0.3*sin(2*PI*(880+160*t)*t)"
        "+0.3*sin(2*PI*1318*t)*(0.5+0.5*sin(2*PI*9*t))"
        "+0.25*sin(2*PI*1760*t)*(0.5+0.5*sin(2*PI*13*t)))",
        "aecho=0.8:0.7:90|170:0.4|0.25",
    ),
    "ambience": (
        "Quiet room ambience",
        8,
        f"{NOISE}*0.6+0.03*sin(2*PI*60*t)",
        "lowpass=240",
    ),
}
# Beds sit under dialogue, so they peak lower than one-off sounds.
BEDS = {"wind": 0.35, "rain": 0.3, "ambience": 0.12}


@lru_cache(maxsize=16)
def effect(key: str) -> bytes:
    if key not in EFFECTS:
        raise NotFoundError()
    _, seconds, formula, shape = EFFECTS[key]
    fade = 0.15 if key in BEDS else 0.02
    try:
        raw = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi",
                "-i", f"aevalsrc='0.5*({formula})':d={seconds}:s=44100",
                "-af",
                f"{shape},afade=t=in:d={fade if key in BEDS else 0},"
                f"afade=t=out:st={seconds - fade}:d={fade}",
                "-t", str(seconds), "-ac", "1", "-f", "s16le", "pipe:1",
            ],
            check=True, capture_output=True, timeout=60,
        ).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError) as exc:
        raise ServiceUnavailableError(
            "effects_unavailable", "Built-in effects need ffmpeg on the server"
        ) from exc
    samples = array("h", raw)
    gain = BEDS.get(key, 0.8) * 32767 / max(1, max(map(abs, samples)))
    return wav(array("h", (int(x * gain) for x in samples)).tobytes(), 44100)


def wav(raw: bytes, rate: int) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(raw)
    return out.getvalue()
