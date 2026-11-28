# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Export any director's frames: GIF (shared palette) from the same frames the MP4 uses."""
from PIL import Image


def export_gif(frames, path, colours=64):
    """frames: [(Pillow image, milliseconds)]. One palette is built from a sample of the frames, then used for all
    of them, so colours do not flicker. Returns the path."""
    if not frames:
        raise ValueError("no frames to export")
    step = max(1, len(frames) // 12)
    sample = [frames[i][0].convert("RGB") for i in range(0, len(frames), step)][:12]
    w, h = sample[0].size
    sheet = Image.new("RGB", (w, h * len(sample)))
    for k, im in enumerate(sample):
        sheet.paste(im, (0, k * h))
    pal = sheet.quantize(colors=colours, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q = [im.convert("RGB").quantize(palette=pal, dither=Image.Dither.NONE) for im, _ in frames]
    q[0].save(str(path), save_all=True, append_images=q[1:], duration=[max(10, int(ms)) for _, ms in frames],
              loop=0, optimize=False, disposal=1)
    return path
