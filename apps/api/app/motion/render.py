"""Turns a reel into MP4 or GIF with local ffmpeg. Never touches source assets."""

import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageOps

from app.motion.compose import duration, frame
from app.motion.schemas import Clip, Reel

QUALITY = {"draft": 30, "standard": 22, "high": 17}


class RenderError(Exception):
    pass


class VideoReader:
    """Sequential decoder for one clip, so long footage never loads into memory."""

    def __init__(self, path: Path, clip: Clip, fps: int, box: tuple[int, int]) -> None:
        self.size = box
        self.fps = fps
        self.index = -1
        self.image: Image.Image | None = None
        w, h = box
        self.process = subprocess.Popen(
            [
                "ffmpeg", "-v", "error", "-nostdin",
                "-protocol_whitelist", "file",
                "-ss", str(clip.offset / 1000), "-i", str(path),
                "-t", str(clip.length / 1000), "-an",
                "-vf",
                f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:-1:-1:color=black@0,format=rgba",
                "-f", "rawvideo", "pipe:1",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )  # fmt: skip

    def at(self, ms: int) -> Image.Image | None:
        # Timestamps are already floored to whole milliseconds.
        target = ((ms + 1) * self.fps - 1) // 1000
        assert self.process.stdout
        while self.index < target:
            data = self.process.stdout.read(self.size[0] * self.size[1] * 4)
            if len(data) < self.size[0] * self.size[1] * 4:
                break
            self.image = Image.frombytes("RGBA", self.size, data)
            self.index += 1
        return self.image

    def close(self) -> None:
        self.process.kill()
        if self.process.stdout:
            self.process.stdout.close()
        self.process.wait()


def output_size(reel: Reel, height: int) -> tuple[int, int]:
    ratio = height / min(reel.width, reel.height)
    return int(reel.width * ratio) // 2 * 2, int(reel.height * ratio) // 2 * 2


def sound(reel: Reel, files: dict[UUID, Path], start: int) -> tuple[list[str], str]:
    inputs: list[str] = []
    chains: list[str] = []
    for track in reel.tracks:
        if track.hidden or track.kind not in ("dialogue", "sound", "music"):
            continue
        for c in track.clips:
            if not c.asset_id:
                continue
            n = len(chains) + 1
            inputs += [
                "-protocol_whitelist", "file",
                "-ss", str(c.offset / 1000), "-t", str(c.length / 1000),
                "-i", str(files[c.asset_id]),
            ]  # fmt: skip
            chain = f"[{n}:a:0]aresample=48000,aformat=channel_layouts=stereo,volume={c.volume}"
            if c.fade_in:
                chain += f",afade=t=in:d={c.fade_in / 1000}"
            if c.fade_out:
                chain += (
                    f",afade=t=out:st={(c.length - c.fade_out) / 1000}"
                    f":d={c.fade_out / 1000}"
                )
            chains.append(f"{chain},adelay={c.start}|{c.start}[a{n}]")
    if not chains:
        return [], ""
    labels = "".join(f"[a{i + 1}]" for i in range(len(chains)))
    # ffmpeg 4.4's amix always divides by the input count, so scale it back.
    mix = (
        f"{labels}amix=inputs={len(chains)}:dropout_transition=100000,"
        f"volume={len(chains)},alimiter=limit=0.95,"
        f"apad,atrim=start={start / 1000},asetpts=PTS-STARTPTS[mix]"
    )
    return inputs, ";".join([*chains, mix])


def render(
    reel: Reel,
    files: dict[UUID, tuple[Path, str]],
    target: Path,
    *,
    kind: str,
    height: int,
    quality: str,
    progress: Callable[[int], None],
    span: tuple[int, int] | None = None,
) -> None:
    if not shutil.which("ffmpeg"):
        raise RenderError("Rendering needs ffmpeg on the server")
    total = duration(reel)
    if not total:
        raise RenderError("Add a clip to the timeline before rendering")
    first, last = span or (0, total)
    length = last - first
    size = output_size(reel, height)
    fps = min(reel.fps, 12) if kind == "gif" else reel.fps
    stills: dict[UUID, Image.Image] = {}
    readers: dict[UUID, VideoReader] = {}

    def source(clip: Clip, local: int) -> Image.Image | None:
        if not clip.asset_id:
            return None
        path, mime = files[clip.asset_id]
        if mime.startswith("video/"):
            if clip.id not in readers:
                readers[clip.id] = VideoReader(path, clip, fps, size)
            return readers[clip.id].at(local)
        if clip.asset_id not in stills:
            with Image.open(path) as im:
                if im.width * im.height > 24_000_000:
                    raise RenderError("Images must be below 24 megapixels")
                art = ImageOps.exif_transpose(im).convert("RGBA")
            art.thumbnail((size[0] * 3, size[1] * 3))
            stills[clip.asset_id] = art
        return stills[clip.asset_id]

    command = [
        "ffmpeg", "-v", "error", "-nostdin", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "pipe:0",
    ]  # fmt: skip
    if kind == "gif":
        command += [
            "-vf",
            "split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse",
            str(target),
        ]
    else:
        inputs, graph = sound(reel, {k: v[0] for k, v in files.items()}, first)
        command += inputs
        if graph:
            command += ["-filter_complex", graph, "-map", "0:v", "-map", "[mix]"]
            command += ["-c:a", "aac", "-b:a", "192k"]
        command += [
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(QUALITY[quality]),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-t", str(length / 1000), str(target),
        ]  # fmt: skip
    count = max(1, round(length * fps / 1000))
    with tempfile.TemporaryFile() as errors:
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=errors)
        assert encoder.stdin
        try:
            shown = -1
            for i in range(count):
                image = frame(reel, first + i * 1000 // fps, size, source)
                encoder.stdin.write(image.convert("RGB").tobytes())
                done = i * 98 // count
                if done != shown:
                    progress(done)
                    shown = done
            encoder.stdin.close()
            if encoder.wait(timeout=600):
                raise RenderError("The encoder could not read one of the media files")
        except BrokenPipeError as exc:
            raise RenderError(
                "The encoder could not read one of the media files"
            ) from exc
        finally:
            if encoder.poll() is None:
                encoder.kill()
                encoder.wait()
            for r in readers.values():
                r.close()


def export_audio(reel: Reel, files: dict[UUID, Path], target: Path) -> None:
    """Mix the timeline's audio on its own, to MP3 or WAV by extension."""
    inputs, graph = sound(reel, files, 0)
    if not graph:
        raise RenderError("Add audio to the timeline before exporting")
    # The mix graph counts inputs from 1, after the picture a render would have.
    command = [
        "ffmpeg", "-v", "error", "-nostdin", "-y",
        "-f", "lavfi", "-i", "anullsrc=d=0.1", *inputs,
        "-filter_complex", graph, "-map", "[mix]",
        "-t", str(duration(reel) / 1000), "-ar", "48000",
        *(["-b:a", "192k"] if target.suffix == ".mp3" else []), str(target),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300, capture_output=True)
