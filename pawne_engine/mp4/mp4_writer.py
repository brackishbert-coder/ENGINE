"""Pawn-E minimal ISO BMFF / MP4 muxer. Standard library only.

Owns MP4 container serialization. Does NOT encode H.264 or AAC.
Inputs are already-encoded access units (H.264 in AVCC length-prefixed form;
AAC raw access units without ADTS headers).

All paths in this entry point must use 7-bit ASCII; all media payload bytes are arbitrary.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os
import struct
import tempfile
from typing import BinaryIO


def u8(v): return struct.pack('>B', v)
def u16(v): return struct.pack('>H', v)
def u24(v): return v.to_bytes(3, 'big')
def u32(v): return struct.pack('>I', v)
def i32(v): return struct.pack('>i', v)
def u64(v): return struct.pack('>Q', v)


def box(name: bytes, content: bytes) -> bytes:
    if len(name) != 4: raise ValueError('box type must be 4 bytes')
    length = 8 + len(content)
    if length <= 0xFFFFFFFF:
        return u32(length) + name + content
    return u32(1) + name + u64(16 + len(content)) + content


def fullbox(name: bytes, version: int, flags: int, content: bytes) -> bytes:
    return box(name, u8(version) + u24(flags) + content)


def ascii_path(path: str | os.PathLike) -> Path:
    text = os.fspath(path)
    if isinstance(text, bytes): raise ValueError('path must be a str, not bytes')
    if any(ord(c) > 127 for c in text): raise ValueError('path is not 7-bit ASCII')
    if '\x00' in text: raise ValueError('NUL in path')
    normalized = str(Path(text).resolve())
    if any(ord(c) > 127 for c in normalized):
        raise ValueError('resolved path is not 7-bit ASCII')
    return Path(text)


def descriptor(tag: int, payload: bytes) -> bytes:
    # ISO/IEC 14496-1 expanding size field, 1-4 bytes.
    n = len(payload)
    if n >= (1 << 28): raise ValueError('descriptor too large')
    groups = [n & 0x7f]
    n >>= 7
    while n:
        groups.insert(0, (n & 0x7f) | 0x80)
        n >>= 7
    return u8(tag) + bytes(groups) + payload


def esds_audio(asc: bytes, bitrate: int = 128000) -> bytes:
    dsi = descriptor(0x05, asc)
    dec_config = descriptor(0x04, b'\x40\x15' + u24(0) + u32(bitrate) + u32(bitrate) + dsi)
    sl = descriptor(0x06, b'\x02')
    es = descriptor(0x03, u16(2) + b'\x00' + dec_config + sl)
    return fullbox(b'esds', 0, 0, es)


def avcc_config(sps: bytes, pps: bytes) -> bytes:
    if len(sps) < 4 or not pps:
        raise ValueError('H.264 SPS and PPS needed to populate avcC')
    if len(sps) > 65535 or len(pps) > 65535: raise ValueError('SPS/PPS too long')
    # lengthSizeMinusOne = 3 -> four byte NAL lengths.
    return box(b'avcC', b'\x01' + sps[1:4] + b'\xff\xe1' + u16(len(sps)) + sps + b'\x01' + u16(len(pps)) + pps)


@dataclass
class Sample:
    payload_offset: int
    size: int
    duration: int
    sync: bool = True
    composition_offset: int = 0


@dataclass
class Track:
    id: int
    kind: str
    timescale: int
    width: int = 0
    height: int = 0
    channels: int = 0
    sample_rate: int = 0
    sps: bytes = b''
    pps: bytes = b''
    asc: bytes = b''
    samples: list[Sample] = field(default_factory=list)

    @property
    def duration(self) -> int:
        return sum(s.duration for s in self.samples)


class MP4Writer:
    """Non-fragmented MP4 writer, sample-accurate time tables.

    Configure video/audio tracks once, then add arbitrary interleaved samples.
    For H.264, use one AVCC access unit per sample, not Annex-B start codes.
    For AAC, use one raw AAC access unit per sample, not ADTS.
    The writer does not infer frame duration or sample timestamps.
    """
    MOVIE_TIMESCALE = 1000

    def __init__(self):
        self.tracks: list[Track] = []
        self._payload = tempfile.TemporaryFile(mode='w+b')
        self._bytes = 0
        self._closed = False

    def add_h264_track(self, width: int, height: int, timescale: int, sps: bytes, pps: bytes) -> int:
        if self._bytes: raise ValueError('tracks must be configured before adding samples')
        if self._kind('video'): raise ValueError('only one video track supported')
        if not (0 < width < 65536 and 0 < height < 65536 and timescale > 0): raise ValueError('invalid dimensions/timescale')
        avcc_config(sps, pps)
        self.tracks.append(Track(len(self.tracks)+1, 'video', timescale, width, height, sps=sps, pps=pps))
        return self.tracks[-1].id

    def add_aac_track(self, sample_rate: int, channels: int, asc: bytes) -> int:
        if self._bytes: raise ValueError('tracks must be configured before adding samples')
        if self._kind('audio'): raise ValueError('only one audio track supported')
        if not (0 < sample_rate <= 65535 and channels in (1,2) and asc): raise ValueError('invalid audio configuration')
        self.tracks.append(Track(len(self.tracks)+1, 'audio', sample_rate, channels=channels, sample_rate=sample_rate, asc=asc))
        return self.tracks[-1].id

    def add_text_track(self, timescale: int = 1000) -> int:
        """A subtitle track (3GPP timed text, 'tx3g'). Add samples with add_text_sample."""
        if self._bytes: raise ValueError('tracks must be configured before adding samples')
        if self._kind('text'): raise ValueError('only one text track supported')
        if timescale <= 0: raise ValueError('invalid timescale')
        self.tracks.append(Track(len(self.tracks)+1, 'text', timescale))
        return self.tracks[-1].id

    def add_text_sample(self, track_id: int, text: str, duration: int) -> None:
        """One subtitle cue lasting `duration` timescale units. An empty string is a gap with nothing shown."""
        data = text.encode('utf-8')
        if len(data) > 0xFFFF: raise ValueError('subtitle too long')
        self.add_sample(track_id, u16(len(data)) + data, duration)

    def set_chapters(self, chapters) -> None:
        """chapters: [(start in seconds, title)], written as a chapter list (Nero 'chpl' box)."""
        out = []
        for start, title in chapters:
            if start < 0: raise ValueError('chapter start cannot be negative')
            raw = str(title).encode('utf-8')[:255]
            out.append((int(round(start * 10_000_000)), raw))
        if len(out) > 255: raise ValueError('at most 255 chapters')
        self.chapters = sorted(out)

    chapters: list = []

    def _kind(self, kind): return next((t for t in self.tracks if t.kind == kind), None)

    def add_sample(self, track_id: int, data: bytes, duration: int, *, keyframe: bool=True, cts_offset: int=0) -> None:
        if self._closed: raise ValueError('writer closed')
        track = next((t for t in self.tracks if t.id == track_id), None)
        if track is None: raise ValueError('unknown track')
        if not isinstance(data, bytes) or not data: raise ValueError('sample must be nonempty bytes')
        if not (0 < duration <= 0xFFFFFFFF): raise ValueError('sample duration must be positive u32')
        if not (-0x80000000 <= cts_offset <= 0x7FFFFFFF): raise ValueError('invalid composition offset')
        if len(data) > 0xFFFFFFFF: raise ValueError('sample larger than 4 GB')
        track.samples.append(Sample(self._bytes, len(data), duration, keyframe, cts_offset))
        self._payload.write(data)
        self._bytes += len(data)

    def write(self, destination: str | os.PathLike) -> Path:
        if self._closed: raise ValueError('writer closed')
        target = ascii_path(destination)
        if not self.tracks or not any(t.samples for t in self.tracks): raise ValueError('no samples')
        for track in self.tracks:
            if not track.samples: raise ValueError(f'{track.kind} track has no samples')
        ftyp = box(b'ftyp', b'isom' + u32(512) + b'isomiso2avc1mp41')
        # mdat uses 64-bit extended size whenever necessary; here we intentionally
        # always use a 64-bit header so payload positions are unambiguous.
        mdat_header = u32(1) + b'mdat' + u64(16 + self._bytes)
        payload_start = len(ftyp) + len(mdat_header)
        moov = self._moov(payload_start)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, 'wb') as out:
            out.write(ftyp)
            out.write(mdat_header)
            self._payload.seek(0)
            while True:
                chunk = self._payload.read(1024 * 1024)
                if not chunk: break
                out.write(chunk)
            out.write(moov)
        return target

    def _moov(self, start: int) -> bytes:
        duration_ms = max((t.duration * self.MOVIE_TIMESCALE + t.timescale - 1) // t.timescale for t in self.tracks)
        if duration_ms > 0xFFFFFFFF: raise ValueError('movie duration exceeds version-0 limit')
        udta = b''
        if self.chapters:
            body = u32(0) + u8(len(self.chapters)) + b''.join(u64(t) + u8(len(n)) + n for t, n in self.chapters)
            udta = box(b'udta', fullbox(b'chpl', 1, 0, body))
        return box(b'moov', self._mvhd(duration_ms) + b''.join(self._trak(t, start) for t in self.tracks) + udta)

    def _mvhd(self, duration: int) -> bytes:
        matrix = (u32(0x10000)+u32(0)+u32(0)+u32(0)+u32(0x10000)+u32(0)+u32(0)+u32(0)+u32(0x40000000))
        return fullbox(b'mvhd', 0, 0, u32(0)+u32(0)+u32(self.MOVIE_TIMESCALE)+u32(duration)+u32(0x10000)+u16(0x100)+u16(0)+u32(0)*2+matrix+u32(0)*6+u32(len(self.tracks)+1))

    def _trak(self, t: Track, start: int) -> bytes:
        duration_ms = (t.duration * self.MOVIE_TIMESCALE + t.timescale - 1) // t.timescale
        if duration_ms > 0xFFFFFFFF or t.duration > 0xFFFFFFFF: raise ValueError('track duration too long')
        matrix = u32(0x10000)+u32(0)+u32(0)+u32(0)+u32(0x10000)+u32(0)+u32(0)+u32(0)+u32(0x40000000)
        tkhd = fullbox(b'tkhd', 0, 7, u32(0)+u32(0)+u32(t.id)+u32(0)+u32(duration_ms)+u32(0)*2+u16(0)+u16(0)+u16(0x100 if t.kind=='audio' else 0)+u16(0)+matrix+u32(t.width << 16)+u32(t.height << 16))
        mdhd = fullbox(b'mdhd', 0, 0, u32(0)+u32(0)+u32(t.timescale)+u32(t.duration)+u16(0x55c4)+u16(0))  # und
        name = {'video': b'VideoHandler\x00', 'audio': b'SoundHandler\x00', 'text': b'SubtitleHandler\x00'}[t.kind]
        hdlr = fullbox(b'hdlr', 0, 0, u32(0)+{'video': b'vide', 'audio': b'soun', 'text': b'text'}[t.kind]+u32(0)*3+name)
        media_header = (fullbox(b'vmhd',0,1,u16(0)*4) if t.kind=='video' else
                        fullbox(b'smhd',0,0,u16(0)*2) if t.kind=='audio' else fullbox(b'nmhd',0,0,b''))
        url = fullbox(b'url ', 0, 1, b'')
        dinf = box(b'dinf', fullbox(b'dref',0,0,u32(1)+url))
        stbl = self._stbl(t, start)
        minf = box(b'minf',media_header+dinf+stbl)
        mdia = box(b'mdia',mdhd+hdlr+minf)
        return box(b'trak',tkhd+mdia)

    def _stbl(self, t: Track, start: int) -> bytes:
        stsd = fullbox(b'stsd',0,0,u32(1)+self._sample_entry(t))
        # Run-length encode decoding durations.
        durations: list[tuple[int,int]]=[]
        for sample in t.samples:
            if durations and durations[-1][1]==sample.duration:
                durations[-1]=(durations[-1][0]+1,sample.duration)
            else: durations.append((1,sample.duration))
        stts = fullbox(b'stts',0,0,u32(len(durations))+b''.join(u32(n)+u32(d) for n,d in durations))
        # One sample per chunk allows arbitrary interleaving across tracks.
        stsc = fullbox(b'stsc',0,0,u32(1)+u32(1)+u32(1)+u32(1))
        stsz = fullbox(b'stsz',0,0,u32(0)+u32(len(t.samples))+b''.join(u32(s.size) for s in t.samples))
        locations = [start+s.payload_offset for s in t.samples]
        if max(locations) <= 0xFFFFFFFF:
            offsets = fullbox(b'stco',0,0,u32(len(locations))+b''.join(u32(n) for n in locations))
        else:
            offsets = fullbox(b'co64',0,0,u32(len(locations))+b''.join(u64(n) for n in locations))
        extras = b''
        if t.kind == 'video':
            indexes = [i+1 for i,s in enumerate(t.samples) if s.sync]
            extras += fullbox(b'stss',0,0,u32(len(indexes))+b''.join(u32(n) for n in indexes))
        if any(s.composition_offset != 0 for s in t.samples):
            entries: list[tuple[int,int]]=[]
            for s in t.samples:
                if entries and entries[-1][1]==s.composition_offset: entries[-1]=(entries[-1][0]+1,s.composition_offset)
                else: entries.append((1,s.composition_offset))
            extras += fullbox(b'ctts',1,0,u32(len(entries))+b''.join(u32(n)+i32(d) for n,d in entries))
        return box(b'stbl',stsd+stts+stsc+stsz+offsets+extras)

    def _sample_entry(self,t: Track) -> bytes:
        common = b'\x00'*6+u16(1)
        if t.kind == 'text':
            style = u16(0)+u16(0)+u16(1)+u8(0)+u8(18)+bytes([255,255,255,255])
            ftab = box(b'ftab', u16(1)+u16(1)+u8(5)+b'Serif')
            return box(b'tx3g', common+u32(0)+bytes([1,0xFF])+bytes(4)+struct.pack('>hhhh',0,0,0,0)+style+ftab)
        if t.kind == 'video':
            visual = (u16(0)+u16(0)+u32(0)*3+u16(t.width)+u16(t.height)+u32(0x480000)*2+
                      u32(0)+u16(1)+b'\x00'*32+u16(24)+u16(0xFFFF))
            return box(b'avc1', common+visual+avcc_config(t.sps,t.pps))
        audio = u16(0)*2+u32(0)+u16(t.channels)+u16(16)+u16(0)+u16(0)+u32(t.sample_rate << 16)
        return box(b'mp4a',common+audio+esds_audio(t.asc))

    def close(self):
        if not self._closed:
            self._payload.close()
            self._closed=True

    def __enter__(self): return self
    def __exit__(self,*args): self.close()
