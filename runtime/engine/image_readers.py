"""Replaceable, finite image readers for the Pawn-E Sheet Engine.

Images are private input sheets; observations are declared *measurements*, never
claims about their semantic content. Multiple images are alternative states X.
A supplied total F over state IDs remains the only source of transition logic.

This module does not load images into Doodle Director or a public renderer.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Callable, Mapping
from collections import deque

from PIL import Image, ImageOps
from .sheet_evaluator import FiniteSheet

@dataclass(frozen=True)
class ImageObservation:
    reader: str
    value: object

@dataclass(frozen=True)
class Reader:
    """An independently supplied image->hashable-observation operation.

    `name` and `read` are declared by the contributing author. The engine does
    not prefer one reader or infer that its output describes image meaning.
    """
    name: str
    read: Callable[[Image.Image], object]


def _sample(im: Image.Image, side: int) -> Image.Image:
    if side < 4 or side > 512:
        raise ValueError('sample side must be in [4, 512]')
    return ImageOps.fit(im.convert('RGB'), (side, side), method=Image.Resampling.BILINEAR)


def color_reader(side: int = 32, quantize: int = 4) -> Reader:
    """Mean-RGB bins; labels are numeric and not color names."""
    if quantize < 2 or quantize > 256:
        raise ValueError('quantize must be [2, 256]')
    def read(im):
        pixels=list(_sample(im,side).get_flattened_data())
        means=[sum(px[ch] for px in pixels)/len(pixels) for ch in range(3)]
        return tuple(min(quantize-1,int(v*quantize/256)) for v in means)
    return Reader(f'color.mean_rgb.q{quantize}.s{side}',read)


def _mask(im,side,threshold):
    if not 0 <= threshold <= 255: raise ValueError('threshold must be [0,255]')
    px=list(_sample(im,side).convert('L').get_flattened_data())
    return [[px[y*side+x] < threshold for x in range(side)] for y in range(side)]


def _components(mask,foreground=True):
    side=len(mask); visited=set(); groups=[]
    for y in range(side):
        for x in range(side):
            if (x,y) in visited or mask[y][x] != foreground:continue
            queue=deque([(x,y)]);visited.add((x,y));comp=[]
            while queue:
                xx,yy=queue.popleft();comp.append((xx,yy))
                for nx,ny in ((xx-1,yy),(xx+1,yy),(xx,yy-1),(xx,yy+1)):
                    if 0<=nx<side and 0<=ny<side and (nx,ny) not in visited and mask[ny][nx]==foreground:
                        visited.add((nx,ny));queue.append((nx,ny))
            groups.append(comp)
    return groups


def geometry_reader(side:int=32,threshold:int=128)->Reader:
    """Threshold-mask area and bounding-box quantization (not object detection)."""
    def read(im):
        mask=_mask(im,side,threshold)
        coords=[(x,y) for y,row in enumerate(mask) for x,on in enumerate(row) if on]
        if not coords:return ('empty',0,(0,0))
        xmin=min(x for x,y in coords);xmax=max(x for x,y in coords)
        ymin=min(y for x,y in coords);ymax=max(y for x,y in coords)
        area_bin=min(7,len(coords)*8//(side*side))
        aspect_bin=min(7,(xmax-xmin+1)*4//max(1,ymax-ymin+1))
        return ('filled',area_bin,(xmax-xmin+1,ymax-ymin+1),aspect_bin)
    return Reader(f'geometry.binary_bbox.s{side}.t{threshold}',read)


def topology_reader(side:int=32,threshold:int=128)->Reader:
    """4-connected threshold-mask component count and enclosed background holes.

    This is topology of a *sampled binary pixel mask*, not topology of the
    physical object or a claim about the subject of the picture.
    """
    def read(im):
        mask=_mask(im,side,threshold)
        objects=len(_components(mask,True))
        background=_components(mask,False)
        holes=sum(not any(x in (0,side-1) or y in (0,side-1) for x,y in c) for c in background)
        return (objects,holes)
    return Reader(f'topology.mask_4connected.s{side}.t{threshold}',read)


def spatial_reader(side:int=32,threshold:int=128)->Reader:
    """Centroid quadrant and per-quadrant occupancy of a sampled dark-pixel mask."""
    def read(im):
        mask=_mask(im,side,threshold)
        coords=[(x,y) for y,row in enumerate(mask) for x,on in enumerate(row) if on]
        if not coords:return ('empty',(0,0,0,0))
        cx=sum(x for x,y in coords)/len(coords)
        cy=sum(y for x,y in coords)/len(coords)
        occupancy=[0,0,0,0]
        for x,y in coords:occupancy[2*(y>=side/2)+(x>=side/2)]+=1
        # normalize occupancy into reproducible coarse integer bins
        bins=tuple(min(4,n*5//len(coords)) for n in occupancy)
        return (int(cx>=side/2),int(cy>=side/2),bins)
    return Reader(f'spatial.dark_pixel_quadrants.s{side}.t{threshold}',read)


def starter_readers(side:int=32)->tuple[Reader,...]:
    return (color_reader(side),geometry_reader(side),topology_reader(side),spatial_reader(side))


def load_private_image(path: str|Path)->Image.Image:
    """Loads a private input in memory; no path or pixel bytes are emitted."""
    with Image.open(path) as im:
        im.load()
        return im.convert('RGB').copy()


def observe(images:Mapping[str,Image.Image], readers):
    """Return reader->(state->value) without recording source pixels or paths."""
    if not images:raise ValueError('at least one image state is required')
    if not readers:raise ValueError('at least one reader is required')
    result={}
    for reader in readers:
        if not isinstance(reader,Reader) or not reader.name or reader.name in result:
            raise ValueError('readers must have unique nonempty names')
        values={}
        for name,im in images.items():
            value=reader.read(im)
            try:hash(value)
            except TypeError as exc:raise TypeError(f'reader {reader.name} returned unhashable value') from exc
            values[name]=value
        result[reader.name]=values
    return result


def image_sheet(images:Mapping[str,Image.Image],transition:Mapping[str,str],readers=None,prior=None)->FiniteSheet:
    readers=tuple(starter_readers() if readers is None else readers)
    measurements=observe(images,readers)
    return FiniteSheet(tuple(images),transition,measurements,prior)


def image_digest(image:Image.Image)->str:
    """Stable digest of actual RGB pixel values and dimensions, not a filename."""
    rgb=image.convert('RGB')
    dims=f'{rgb.width}x{rgb.height}:RGB:'.encode('ascii')
    return sha256(dims+rgb.tobytes()).hexdigest()


def summarize_measurements(images, readers=None):
    readers=tuple(starter_readers() if readers is None else readers)
    values=observe(images,readers)
    return {'states':tuple(images), 'reader_observations':values,
            'input_sha256':{name:image_digest(image) for name,image in images.items()},
            'statement':'These are measurements of declared readers, not semantic interpretations or commands.'}
