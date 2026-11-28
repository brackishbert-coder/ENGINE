# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Read back an MP4 this engine wrote: its tracks, and where every sample sits.

The writer (mp4_writer.py) puts one sample in a chunk and writes every size and offset out in full, so
nothing here has to guess. Only what the writer makes is read: one video track (avc1), one audio track
(mp4a), an optional text track, and the chapter list. Anything else is refused in plain words.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path


class Mp4ReadError(ValueError):
    pass


CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"udta"}


def boxes(data, start=0, end=None):
    """-> (type, payload start, payload end) of each box directly inside [start, end)"""
    end = len(data) if end is None else end
    off = start
    while off + 8 <= end:
        size = struct.unpack_from(">I", data, off)[0]
        kind = data[off + 4:off + 8]
        head = 8
        if size == 1:
            size = struct.unpack_from(">Q", data, off + 8)[0]
            head = 16
        elif size == 0:
            size = end - off
        if size < head or off + size > end:
            raise Mp4ReadError("box %r at %d has a bad size (%d)" % (kind, off, size))
        yield kind, off + head, off + size
        off += size


def find(data, path, start=0, end=None):
    """find(data, [b'moov', b'trak']) -> the first such box as (payload start, payload end), or None"""
    here = [(start, len(data) if end is None else end)]
    for want in path:
        found = None
        for s, e in here:
            for kind, ps, pe in boxes(data, s, e):
                if kind == want:
                    found = (ps, pe)
                    break
            if found:
                break
        if not found:
            return None
        here = [found]
    return here[0]


def find_all(data, want, start, end):
    return [(ps, pe) for kind, ps, pe in boxes(data, start, end) if kind == want]


@dataclass
class ReadTrack:
    kind: str                      # video, audio or text
    timescale: int
    width: int = 0
    height: int = 0
    channels: int = 0
    sample_rate: int = 0
    sps: bytes = b""
    pps: bytes = b""
    asc: bytes = b""
    samples: list = field(default_factory=list)      # (offset, size, duration, sync, cts_offset)

    @property
    def duration(self):
        return sum(s[2] for s in self.samples)


@dataclass
class ReadFile:
    path: Path
    tracks: list
    chapters: list = field(default_factory=list)     # (seconds, title)

    def track(self, kind):
        return next((t for t in self.tracks if t.kind == kind), None)


def _table(data, start, end, name):
    hit = find(data, [name], start, end)
    if hit is None:
        return None
    s, e = hit
    return data[s + 4:e]                              # past version and flags


VISUAL_ENTRY_HEADER = 78        # 8 common + 70 visual, before any child box
AUDIO_ENTRY_HEADER = 28         # 8 common + 20 audio


def _avcc(data, s, e):
    hit = find(data, [b"avcC"], s + VISUAL_ENTRY_HEADER, e)
    if hit is None:
        raise Mp4ReadError("an avc1 entry with no avcC")
    a, _ = hit
    n = data[a + 5] & 0x1F
    off = a + 6
    sps = []
    for _ in range(n):
        length = struct.unpack_from(">H", data, off)[0]
        sps.append(bytes(data[off + 2:off + 2 + length]))
        off += 2 + length
    count = data[off]
    off += 1
    pps = []
    for _ in range(count):
        length = struct.unpack_from(">H", data, off)[0]
        pps.append(bytes(data[off + 2:off + 2 + length]))
        off += 2 + length
    if len(sps) != 1 or len(pps) != 1:
        raise Mp4ReadError("this reader takes one SPS and one PPS, found %d and %d" % (len(sps), len(pps)))
    return sps[0], pps[0]


def _esds_asc(data, s, e):
    hit = find(data, [b"esds"], s + AUDIO_ENTRY_HEADER, e)
    if hit is None:
        raise Mp4ReadError("an mp4a entry with no esds")
    a, b = hit
    off = a + 4                                        # version and flags
    def descriptor(off):
        tag = data[off]; off += 1
        length = 0
        for _ in range(4):
            byte = data[off]; off += 1
            length = (length << 7) | (byte & 0x7F)
            if not byte & 0x80:
                break
        return tag, off, off + length
    tag, body, stop = descriptor(off)
    if tag != 0x03:
        raise Mp4ReadError("esds does not start with an ES descriptor")
    body += 2
    flags = data[body]; body += 1
    if flags & 0x80:
        body += 2
    if flags & 0x40:
        body += 1 + data[body]
    if flags & 0x20:
        body += 2
    tag, dec, stop = descriptor(body)
    if tag != 0x04:
        raise Mp4ReadError("esds has no decoder configuration")
    tag, asc, stop = descriptor(dec + 13)
    if tag != 0x05:
        raise Mp4ReadError("esds has no audio specific config")
    return bytes(data[asc:stop])


def read(path) -> ReadFile:
    """Every track of an MP4 this engine wrote, with each sample's place in the file."""
    path = Path(path)
    data = memoryview(path.read_bytes())
    moov = find(data, [b"moov"])
    if moov is None:
        raise Mp4ReadError("%s has no moov box; is it an MP4?" % path)
    tracks = []
    for ts, te in find_all(data, b"trak", *moov):
        mdia = find(data, [b"mdia"], ts, te)
        if mdia is None:
            raise Mp4ReadError("a track with no mdia")
        mdhd = _table(data, *mdia, b"mdhd")
        timescale, duration = struct.unpack_from(">II", mdhd, 8)
        hdlr = _table(data, *mdia, b"hdlr")
        handler = bytes(hdlr[4:8])
        kind = {b"vide": "video", b"soun": "audio", b"text": "text"}.get(handler)
        if kind is None:
            raise Mp4ReadError("unknown handler %r" % handler)
        stbl = find(data, [b"minf", b"stbl"], *mdia)
        if stbl is None:
            raise Mp4ReadError("a track with no sample table")
        t = ReadTrack(kind, timescale)

        stsd = find(data, [b"stsd"], *stbl)
        entries = list(boxes(data, stsd[0] + 8, stsd[1]))
        if len(entries) != 1:
            raise Mp4ReadError("this reader takes one sample entry per track, found %d" % len(entries))
        name, es, ee = entries[0]
        if kind == "video":
            if name != b"avc1":
                raise Mp4ReadError("the video track is %r, not avc1" % name)
            t.width, t.height = struct.unpack_from(">HH", data, es + 24)
            t.sps, t.pps = _avcc(data, es, ee)
        elif kind == "audio":
            if name != b"mp4a":
                raise Mp4ReadError("the audio track is %r, not mp4a" % name)
            t.channels = struct.unpack_from(">H", data, es + 16)[0]
            t.sample_rate = struct.unpack_from(">I", data, es + 24)[0] >> 16
            t.asc = _esds_asc(data, es, ee)

        sizes_raw = _table(data, *stbl, b"stsz")
        fixed, count = struct.unpack_from(">II", sizes_raw, 0)
        sizes = ([fixed] * count if fixed else
                 list(struct.unpack_from(">%dI" % count, sizes_raw, 8)))

        stts_raw = _table(data, *stbl, b"stts")
        n = struct.unpack_from(">I", stts_raw, 0)[0]
        durations = []
        for i in range(n):
            many, each = struct.unpack_from(">II", stts_raw, 4 + 8 * i)
            durations.extend([each] * many)

        stco_raw = _table(data, *stbl, b"stco")
        if stco_raw is not None:
            k = struct.unpack_from(">I", stco_raw, 0)[0]
            offsets = list(struct.unpack_from(">%dI" % k, stco_raw, 4))
        else:
            co64 = _table(data, *stbl, b"co64")
            if co64 is None:
                raise Mp4ReadError("a track with no chunk offsets")
            k = struct.unpack_from(">I", co64, 0)[0]
            offsets = list(struct.unpack_from(">%dQ" % k, co64, 4))

        stsc_raw = _table(data, *stbl, b"stsc")
        runs = struct.unpack_from(">I", stsc_raw, 0)[0]
        per_chunk = {struct.unpack_from(">III", stsc_raw, 4 + 12 * i)[1] for i in range(runs)}
        if per_chunk != {1}:
            raise Mp4ReadError("this reader takes one sample per chunk, which is what the engine's writer makes")
        if not (len(sizes) == len(durations) == len(offsets) == count):
            raise Mp4ReadError("the sample tables disagree: %d sizes, %d durations, %d offsets"
                               % (len(sizes), len(durations), len(offsets)))

        sync = set(range(1, count + 1))
        stss_raw = _table(data, *stbl, b"stss")
        if stss_raw is not None:
            k = struct.unpack_from(">I", stss_raw, 0)[0]
            sync = set(struct.unpack_from(">%dI" % k, stss_raw, 4))

        cts = [0] * count
        ctts_raw = _table(data, *stbl, b"ctts")
        if ctts_raw is not None:
            k = struct.unpack_from(">I", ctts_raw, 0)[0]
            at = 0
            for i in range(k):
                many, off = struct.unpack_from(">Ii", ctts_raw, 4 + 8 * i)
                for _ in range(many):
                    if at < count:
                        cts[at] = off
                    at += 1

        t.samples = [(offsets[i], sizes[i], durations[i], (i + 1) in sync, cts[i]) for i in range(count)]
        if t.duration != duration:
            raise Mp4ReadError("the %s track's durations add to %d but mdhd says %d" % (kind, t.duration, duration))
        tracks.append(t)

    chapters = []
    chpl = find(data, [b"udta", b"chpl"], *moov)
    if chpl is not None:
        s, e = chpl
        off = s + 4 + 4                                 # version and flags, then a reserved word
        how_many = data[off]; off += 1
        for _ in range(how_many):
            when = struct.unpack_from(">Q", data, off)[0]; off += 8
            length = data[off]; off += 1
            chapters.append((when / 10_000_000.0, bytes(data[off:off + length]).decode("utf-8", "replace")))
            off += length
    return ReadFile(path, tracks, chapters)


def samples_of(path, track):
    """Read the bytes of each of a track's samples, in order."""
    with open(path, "rb") as f:
        for offset, size, duration, sync, cts in track.samples:
            f.seek(offset)
            data = f.read(size)
            if len(data) != size:
                raise Mp4ReadError("%s ends before sample at %d (%d bytes)" % (path, offset, size))
            yield data, duration, sync, cts
