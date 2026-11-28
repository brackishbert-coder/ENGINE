"""Private image analysis. Exports only observations, never image pixels.

Must be invoked explicitly; no private source included in demo or public render.
"""
from pathlib import Path
from engine.image_readers import load_private_image,observe,starter_readers
import json

def prepare(image_paths, destination):
    images={str(k):load_private_image(v) for k,v in image_paths.items()}
    result=observe(images,starter_readers())
    Path(destination).write_text(json.dumps(result,indent=2)+'\n')
    return result
