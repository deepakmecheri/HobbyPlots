#!/usr/bin/env python3
"""Capture a Shader Toy portable HTML export in headless Chromium."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
from fractions import Fraction
from pathlib import Path


FRAME_NAME = re.compile(r"[0-9]{7}\.png")


def positive_int(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return n


def arguments():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=("The canvas fits the viewport at the HTML's aspect ratio. By default, output goes beside "
                "the HTML and replaces an existing export only after capture succeeds. Requires agent-browser "
                "and a portable export with CCapture; GIF, MP4, and WebM also require FFmpeg."),
    )
    parser.add_argument("html", type=Path, help="Shader Toy portable HTML export")
    parser.add_argument("--fps", required=True, type=positive_int)
    length = parser.add_mutually_exclusive_group(required=True)
    length.add_argument("--duration", help="seconds (must yield a whole number of frames)")
    length.add_argument("--frames", type=positive_int)
    parser.add_argument("--format", choices=("png", "gif", "mp4", "webm"), default="png")
    parser.add_argument("--width", type=positive_int, default=720, help="viewport width (default: 720)")
    parser.add_argument("--height", type=positive_int, default=720, help="viewport height (default: 720)")
    parser.add_argument("--output", type=Path, help="output directory for PNG or file path for video")
    args = parser.parse_args()

    if args.duration is not None:
        try:
            total = Fraction(args.duration) * args.fps
        except (ValueError, ZeroDivisionError):
            parser.error("--duration must be a positive number of seconds")
        if total <= 0 or total.denominator != 1:
            parser.error("--duration × --fps must be a positive whole number of frames; use --frames for exact control")
        args.frames = int(total)
    if args.frames > 10_000_000:
        parser.error("this capture supports at most 10,000,000 numbered frames")
    if args.format == "gif" and (args.fps > 50 or 100 % args.fps):
        parser.error("GIF needs an exact delay of at least 20 ms; try --fps 20, 25, or 50")
    if not args.html.is_file() or args.html.suffix.lower() not in (".htm", ".html"):
        parser.error(f"not an HTML file: {args.html}")
    args.html = args.html.absolute()
    suffix = "-frames" if args.format == "png" else f".{args.format}"
    args.output = (args.output or args.html.with_name(args.html.stem + suffix)).absolute()
    if args.format != "png" and args.output.suffix.lower() != suffix:
        parser.error(f"--output must end in {suffix} for {args.format}")
    return args


def check_destination(path, png):
    if path.is_symlink():
        raise RuntimeError(f"refusing to overwrite a symlink: {path}")
    if not path.exists():
        return
    if png and path.is_dir() and all(
        item.is_file() and not item.is_symlink() and FRAME_NAME.fullmatch(item.name)
        for item in path.iterdir()
    ):
        return
    if not png and path.is_file():
        return
    raise RuntimeError(f"refusing to overwrite an incompatible destination or directory with unrelated files: {path}")


def capture(args, downloads):
    # A unique browser session avoids touching any browser the user already has open.
    env = {**os.environ, "AGENT_BROWSER_SESSION": f"shader-render-{uuid.uuid4().hex[:12]}"}

    def browser(*command, script=None, check=True, timeout=45):
        result = subprocess.run(
            ["agent-browser", *command], input=script, text=True, capture_output=True,
            env=env, timeout=timeout,
        )
        if check and result.returncode:
            detail = (result.stdout + result.stderr).strip()
            raise RuntimeError(f"agent-browser {command[0]} failed: {detail}")
        return result.stdout.strip()

    try:
        browser("--download-path", str(downloads), "--args", "--enable-unsafe-swiftshader",
                "open", args.html.as_uri())
        browser("set", "viewport", str(args.width), str(args.height))
        browser("wait", "--load", "load")
        # Bypass the Record button and its baked-in duration/format. CCapture advances
        # the clock in fixed steps and automatically stops/saves at frameLimit.
        dimensions = browser("eval", "--stdin", script=f"""
(() => {{
    if (typeof CCapture !== 'function' || typeof frameCounter === 'undefined' ||
        typeof failedBufferNames === 'undefined' || typeof recordCCapture !== 'function') {{
        throw new Error('Expected a loaded Shader Toy portable HTML export with CCapture. Check CDN access.');
    }}
    if (failedBufferNames.size || gl.isContextLost()) {{
        throw new Error('Shader failed to load: ' + [...failedBufferNames].join(', '));
    }}
    if (offlineRecording || recorder !== null) throw new Error('Already recording');
    startingTime = 0;
    pausedTime = 0;
    frameCounter = 0;
    paused = false;
    recorder = new CCapture({{format: 'png', framerate: {args.fps}, frameLimit: {args.frames}}});
    offlineRecording = true;
    recorder.start();
    clock.start();
    return [canvas.width, canvas.height].join(' × ');
}})()
""")
        print(f"Capturing {args.frames} frames at {args.fps} fps ({dimensions.strip(chr(34))})…", flush=True)
        deadline = time.monotonic() + max(120, args.frames * 2)
        while time.monotonic() < deadline:
            archives = list(downloads.glob("*.tar"))
            if archives:
                return archives[0]
            time.sleep(0.25)
        raise RuntimeError("timed out waiting for the PNG archive")
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        try:
            errors = browser("errors", check=False, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            errors = ""
        raise RuntimeError(f"{exc}\n{errors}".strip()) from exc
    finally:
        try:
            browser("close", check=False, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass


def unpack(archive, frames, count):
    frames.mkdir()
    with tarfile.open(archive, "r:") as tar:
        for index, member in enumerate(tar):
            name = f"{index:07d}.png"
            if index >= count or member.name != name or not member.isfile():
                raise RuntimeError(f"unexpected item in capture archive: {member.name}")
            with tar.extractfile(member) as source, (frames / name).open("xb") as target:
                shutil.copyfileobj(source, target)
    actual = sum(1 for _ in frames.iterdir())
    if actual != count:
        raise RuntimeError(f"expected {count} frames, got {actual}")


def encode(args, frames, output):
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
               "-framerate", str(args.fps), "-i", str(frames / "%07d.png")]
    if args.format == "mp4":
        command += ["-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    elif args.format == "webm":
        command += ["-c:v", "libvpx-vp9", "-crf", "15", "-b:v", "0", "-pix_fmt", "yuv444p"]
    else:
        command += ["-vf", "split[a][b];[a]palettegen[p];[b][p]paletteuse",
                    "-loop", "0", "-final_delay", str(100 // args.fps)]
    subprocess.run([*command, str(output)], check=True)


def publish(staged, output, png):
    check_destination(output, png)
    if png and output.exists():
        # Replacing a populated directory takes two renames; retain a rollback copy.
        backup = staged.parent / "previous-frames"
        output.rename(backup)
        try:
            staged.rename(output)
        except BaseException:
            backup.rename(output)
            raise
    else:
        staged.replace(output)


def main():
    args = arguments()
    png = args.format == "png"
    try:
        for tool in ("agent-browser",) if png else ("agent-browser", "ffmpeg"):
            if not shutil.which(tool):
                raise RuntimeError(f"required command not found: {tool}")
        check_destination(args.output, png)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".shader-render-", dir=args.output.parent) as temp:
            work = Path(temp)
            downloads = work / "downloads"
            downloads.mkdir()
            archive = capture(args, downloads)
            frames = work / "frames"
            unpack(archive, frames, args.frames)
            artifact = frames
            if not png:
                artifact = work / f"video.{args.format}"
                encode(args, frames, artifact)
            publish(artifact, args.output, png)
        print(f"Saved {args.output}")
        return 0
    except (RuntimeError, OSError, tarfile.TarError, subprocess.SubprocessError) as exc:
        print(f"render-shader: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("render-shader: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
