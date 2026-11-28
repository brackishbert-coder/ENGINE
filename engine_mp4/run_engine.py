"""Pawn-E owned MP4 engine CLI. Paths validated as 7-bit ASCII before loading code.

This tool does not interpret seeds, image files, or audio formats; caller-supplied
Python source provides an existing Doodle Director and optional PCM samples.
"""
from __future__ import annotations
import argparse
import runpy
import sys
from pathlib import Path
from mp4_writer import ascii_path
from director_bridge import render_director_mp4
from credits import append_credits, DEFAULT_CREDITS


def checked_path(s: str) -> Path:
    
    try:
        return ascii_path(s)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def positive_int(s: str) -> int:
    n = int(s)
    if n < 1:
        raise argparse.ArgumentTypeError('must be positive')
    return n


def entry(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Pawn-E self-authored H.264/AAC MP4 renderer')
    parser.add_argument('--director-script', type=checked_path,
                        help='trusted .py file defining build_director()')
    parser.add_argument('--audio-script', type=checked_path,
                        help='optional trusted .py file defining make_pcm(n)')
    parser.add_argument('--output', type=checked_path, help='destination .mp4')
    parser.add_argument('--fps', type=positive_int, default=12)
    parser.add_argument('--width', type=positive_int, default=720)
    parser.add_argument('--height', type=positive_int, default=480)
    parser.add_argument('--channels', type=int, choices=(1, 2), default=2)
    parser.add_argument('--max-sfb', type=int, default=12)
    parser.add_argument('--credit', action='append', default=[], metavar='NAME',
                        help='add a credited collaborator; repeat for multiple names')
    parser.add_argument('--check', action='store_true', help='verify local runtime only; needs no content')
    args = parser.parse_args(argv)
    if args.check:
        try:
            from PIL import Image
            import doodle_director_original
            import h264_encoder, aac_encoder, mp4_writer
        except ImportError as exc:
            parser.exit(2, f'missing runtime dependency: {exc}\n')
        print('READY: own video/audio/MP4 code loaded; Pillow available for Director drawing')
        return 0
    if args.director_script is None or args.output is None:
        parser.error('--director-script and --output required unless --check')
    if args.output.suffix.lower() != '.mp4':
        parser.error('--output must end in .mp4')
    if not args.director_script.is_file():
        parser.error(f'director script not found: {args.director_script}')
    if args.audio_script is not None and not args.audio_script.is_file():
        parser.error(f'audio script not found: {args.audio_script}')
    # Only execute explicitly supplied trusted source, never untrusted seed data.
    scene = runpy.run_path(str(args.director_script))
    build = scene.get('build_director')
    if not callable(build):
        parser.error('director script must define build_director()')
    pcm_provider = None
    if args.audio_script is not None:
        audio = runpy.run_path(str(args.audio_script))
        pcm_provider = audio.get('make_pcm')
        if not callable(pcm_provider):
            parser.error('audio script must define make_pcm(sample_count)')
    director = build()
    append_credits(director, args.credit)
    result = render_director_mp4(director, args.output, fps=args.fps,
        width=args.width, height=args.height, channels=args.channels,
        max_sfb=args.max_sfb, pcm_provider=pcm_provider)
    print(result)
    return 0


if __name__ == '__main__':
    sys.exit(entry())
