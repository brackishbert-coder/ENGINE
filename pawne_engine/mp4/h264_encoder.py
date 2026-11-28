"""Small original H.264/AVC Baseline encoder: all-IDR I_PCM macroblocks.

Only Python standard library. No external codec or graphics dependency.
Input: packed RGB24, width*height*3 bytes, row-major, top-down.
Output: AVCC access unit (4-byte big-endian NAL length + IDR NAL).
Every output macroblock is I_PCM: *no lossy quantization after RGB->YUV420*.
The chroma subsampling and color transform themselves are lossy.
No interframe compression; this is a validity/independence milestone, not
high-efficiency H.264 compression. A substantial bitrate is expected.
"""
from __future__ import annotations

import struct


def ue_bits(n: int) -> str:
    if n < 0: raise ValueError('negative unsigned Exp-Golomb')
    v = n + 1
    b = format(v, 'b')
    return '0' * (len(b)-1) + b


def se_bits(n: int) -> str:
    return ue_bits(-2*n if n <= 0 else 2*n-1)


class BitWriter:
    def __init__(self):
        self.data = bytearray()
        self.acc = 0
        self.count = 0

    def bit(self, v: int):
        self.acc = (self.acc << 1) | (v & 1)
        self.count += 1
        if self.count == 8:
            self.data.append(self.acc)
            self.acc = self.count = 0

    def bits(self, value: int, width: int):
        if not 0 <= value < (1 << width): raise ValueError('bit field out of range')
        for j in range(width-1,-1,-1): self.bit(value >> j)

    def seq(self, pattern: str):
        for c in pattern: self.bit(c == '1')

    def ue(self, n: int): self.seq(ue_bits(n))
    def se(self, n: int): self.seq(se_bits(n))

    def align_zero(self):
        while self.count: self.bit(0)

    def raw(self, data: bytes | bytearray):
        if self.count: raise ValueError('raw bytes require alignment')
        self.data.extend(data)

    def trailing(self):
        self.bit(1)
        self.align_zero()

    def bytes(self):
        if self.count: raise ValueError('unfinished byte')
        return bytes(self.data)


def nal(header: int, rbsp: bytes) -> bytes:
    # Annex B emulation prevention is required even when NALs are delivered
    # in AVCC length-prefixed format. Escape 00 00 {00,01,02,03} sequences.
    out = bytearray([header])
    zero = 0
    for b in rbsp:
        if zero >= 2 and b <= 3:
            out.append(3)
            zero = 0
        out.append(b)
        zero = (zero + 1) if b == 0 else 0
    return bytes(out)


def clamp8(x: int) -> int:
    return 0 if x < 0 else 255 if x > 255 else x


def rgb_to_yuv420(rgb: bytes, width: int, height: int):
    """Colour conversion with numpy (about a hundred times faster than the reference loop below, same numbers; the tests compare them)."""
    from .h264_motion import rgb_to_yuv420_np
    y, cb, cr, w, h = rgb_to_yuv420_np(rgb, width, height)
    return y.tobytes(), cb.tobytes(), cr.tobytes(), w, h


def rgb_to_yuv420_reference(rgb: bytes, width: int, height: int):
    """BT.601 limited range integer approximation; edge replicate to 16x16 MBs.

    Requires even display dimensions. Chroma averages 2x2 RGB samples,
    rounding once per block, then converts to 8-bit Cb/Cr.
    """
    if len(rgb) != width * height * 3:
        raise ValueError('RGB byte count must equal width*height*3')
    w = (width + 15) & ~15
    h = (height + 15) & ~15
    y = bytearray(w*h)
    cb = bytearray(w*h//4)
    cr = bytearray(w*h//4)
    # BT.601 studio-swing approximations compatible with integer decoders.
    for row in range(h):
        sy = min(row, height-1)
        for col in range(w):
            sx = min(col, width-1)
            q = (sy*width+sx)*3
            r,g,b = rgb[q:q+3]
            y[row*w+col] = clamp8(((66*r+129*g+25*b+128)>>8)+16)
    for row in range(0,h,2):
        for col in range(0,w,2):
            rsum=gsum=bsum=0
            for dy in (0,1):
                for dx in (0,1):
                    sx=min(col+dx,width-1); sy=min(row+dy,height-1)
                    q=(sy*width+sx)*3
                    r,g,b=rgb[q:q+3]
                    rsum+=r; gsum+=g; bsum+=b
            r=(rsum+2)//4; g=(gsum+2)//4; b=(bsum+2)//4
            p=(row//2)*(w//2)+(col//2)
            cb[p]=clamp8(((-38*r-74*g+112*b+128)>>8)+128)
            cr[p]=clamp8(((112*r-94*g-18*b+128)>>8)+128)
    return bytes(y),bytes(cb),bytes(cr),w,h


class H264Encoder:
    """Entire-picture keyframes, 8-bit YUV420 planar AVC Baseline I_PCM."""
    def __init__(self,width:int,height:int,fps:int=30):
        if not isinstance(width,int) or not isinstance(height,int) or not 1 <= width <= 65520 or not 1 <= height <= 65520:
            raise ValueError('invalid frame dimensions')
        if width % 2 or height % 2:
            raise ValueError('H.264 YUV420 requires even display dimensions')
        if not isinstance(fps,int) or not 1 <= fps <= 120:
            raise ValueError('fps out of range')
        self.width=width; self.height=height; self.fps=fps
        self.padw=(width+15)&~15; self.padh=(height+15)&~15
        if (self.padw//16)*(self.padh//16) >= 65536:
            raise ValueError('macroblock count exceeds this minimal encoder bound')
        self.sps=self._sps()
        self.pps=self._pps()

    def _sps(self)->bytes:
        b=BitWriter()
        b.bits(66,8)                 # profile_idc Baseline
        b.bits(0xC0,8)               # constraint_set0,1; reserved six bits 0
        b.bits(40,8)                 # level_idc 4.0; suitable for large frames
        b.ue(0)                      # seq_parameter_set_id
        b.ue(0)                      # log2_max_frame_num_minus4 (4-bit frame_num)
        b.ue(2)                      # pic_order_cnt_type 2
        b.ue(1)                      # max_num_ref_frames 1 for P-skip references
        b.bit(0)                     # gaps_in_frame_num_value_allowed_flag
        b.ue(self.padw//16-1)
        b.ue(self.padh//16-1)
        b.bit(1)                     # frame_mbs_only_flag
        b.bit(1)                     # direct_8x8_inference_flag
        crop=(self.padw!=self.width or self.padh!=self.height)
        b.bit(crop)
        if crop:
            # YUV420 crop units: 2 pixels x 2 pixels (requires even dimensions)
            # Odd dimensions cannot be expressed exactly in progressive 4:2:0
            # cropping; reject to avoid silent loss of a row or column.
            if self.width%2 or self.height%2:
                raise ValueError('H.264 YUV420 requires even display dimensions')
            b.ue(0); b.ue((self.padw-self.width)//2)
            b.ue(0); b.ue((self.padh-self.height)//2)
        b.bit(1)                     # vui_parameters_present_flag
        b.bit(0)                     # aspect_ratio_info_present_flag
        b.bit(0)                     # overscan_info_present_flag
        b.bit(1)                     # video_signal_type_present_flag
        b.bits(5,3)                  # video_format unspecified
        b.bit(0)                     # video_full_range_flag (limited range)
        b.bit(1)                     # colour_description_present_flag
        b.bits(6,8); b.bits(6,8); b.bits(6,8) # SMPTE 170M / BT.601 matrix
        b.bit(0)                     # chroma_loc_info_present_flag
        b.bit(1)                     # timing_info_present_flag
        b.bits(1,32); b.bits(2*self.fps,32)
        b.bit(1)                     # fixed_frame_rate_flag
        b.bit(0)                     # nal_hrd_parameters_present_flag
        b.bit(0)                     # vcl_hrd_parameters_present_flag
        b.bit(0)                     # pic_struct_present_flag
        b.bit(0)                     # bitstream_restriction_flag
        b.trailing()
        return nal(0x67,b.bytes())

    def _pps(self)->bytes:
        b=BitWriter()
        b.ue(0); b.ue(0)            # pic_parameter_set_id, seq_parameter_set_id
        b.bit(0)                    # entropy_coding_mode_flag = CAVLC
        b.bit(0)                    # bottom_field_pic_order_in_frame_present_flag
        b.ue(0)                     # num_slice_groups_minus1
        b.ue(0); b.ue(0)            # num_ref_idx_l0/l1_default_active_minus1
        b.bit(0)                    # weighted_pred_flag
        b.bits(0,2)                 # weighted_bipred_idc
        b.se(0); b.se(0); b.se(0)    # pic_init_qp_minus26, qs_minus26, chroma_qp_index_offset
        b.bit(1)                    # deblocking_filter_control_present_flag
        b.bit(0)                    # constrained_intra_pred_flag
        b.bit(0)                    # redundant_pic_cnt_present_flag
        b.trailing()
        return nal(0x68,b.bytes())

    def encode_yuv420(self,y:bytes,cb:bytes,cr:bytes,frame_number:int=0)->bytes:
        w,h=self.padw,self.padh
        if len(y)!=w*h or len(cb)!=w*h//4 or len(cr)!=w*h//4:
            raise ValueError('planar YUV420 data must match padded dimensions')
        b=BitWriter()
        b.ue(0)                     # first_mb_in_slice
        b.ue(2)                     # slice_type I
        b.ue(0)                     # pic_parameter_set_id
        b.bits(0,4)                 # frame_num: always 0 on a keyframe (IDR)
        b.ue(frame_number%65535)    # idr_pic_id
        b.bit(0); b.bit(0)          # no_output_of_prior_pics_flag,long_term_reference_flag
        b.se(0)                     # slice_qp_delta
        b.ue(1)                     # disable_deblocking_filter_idc
        for my in range(0,h,16):
            for mx in range(0,w,16):
                b.ue(25)            # I_PCM macroblock type, I-slice mapping
                b.align_zero()      # pcm_alignment_zero_bit
                for dy in range(16):
                    off=(my+dy)*w+mx
                    b.raw(y[off:off+16])
                for plane in (cb,cr):
                    for dy in range(8):
                        off=(my//2+dy)*(w//2)+mx//2
                        b.raw(plane[off:off+8])
        b.trailing()
        payload=nal(0x65,b.bytes()) # IDR, nal_ref_idc=3
        return struct.pack('>I',len(payload))+payload

    def encode_p_skip_pcm(self, y:bytes, cb:bytes, cr:bytes,
                          ref_y:bytes, ref_cb:bytes, ref_cr:bytes,
                          frame_number:int) -> bytes:
        """Reference P picture: skip unchanged 16x16 blocks, I_PCM changed blocks.

        A skipped P macroblock has zero motion and zero residual. With one
        reference frame the referenced samples are reconstructed exactly.
        Changed macroblocks use H.264 P-slice I_PCM (mb_type=30).
        We do not use lossy quantization, search, or a third-party codec.
        """
        w,h=self.padw,self.padh
        if any(len(a)!=n for a,n in ((y,w*h),(cb,w*h//4),(cr,w*h//4),
                (ref_y,w*h),(ref_cb,w*h//4),(ref_cr,w*h//4))):
            raise ValueError('invalid padded YUV plane lengths')
        b=BitWriter()
        b.ue(0)                    # first_mb_in_slice
        b.ue(0)                    # slice_type P
        b.ue(0)                    # pic_parameter_set_id
        b.bits(frame_number%16,4) # frame_num
        b.bit(0)                   # num_ref_idx_active_override_flag
        b.bit(0)                   # ref_pic_list_modification_flag_l0
        b.bit(0)                   # adaptive_ref_pic_marking_mode_flag
        b.se(0)                    # slice_qp_delta
        b.ue(1)                    # disable_deblocking_filter_idc
        run=0
        for my in range(0,h,16):
            for mx in range(0,w,16):
                changed=False
                for dy in range(16):
                    off=(my+dy)*w+mx
                    if y[off:off+16] != ref_y[off:off+16]:
                        changed=True;break
                if not changed:
                    for a,z in ((cb,ref_cb),(cr,ref_cr)):
                        for dy in range(8):
                            off=(my//2+dy)*(w//2)+mx//2
                            if a[off:off+8] != z[off:off+8]:
                                changed=True;break
                        if changed:break
                if not changed:
                    run+=1
                    continue
                b.ue(run)          # mb_skip_run
                run=0
                b.ue(30)           # I_PCM in P-slice macroblock table
                b.align_zero()
                for dy in range(16):
                    off=(my+dy)*w+mx
                    b.raw(y[off:off+16])
                for plane in (cb,cr):
                    for dy in range(8):
                        off=(my//2+dy)*(w//2)+mx//2
                        b.raw(plane[off:off+8])
        if run:
            b.ue(run)
        b.trailing()
        payload=nal(0x41,b.bytes())  # non-IDR reference picture, nal_ref_idc=2
        return struct.pack('>I',len(payload))+payload


    def encode_rgb24(self,rgb:bytes,frame_number:int=0)->bytes:
        y,cb,cr,_,_=rgb_to_yuv420(rgb,self.width,self.height)
        return self.encode_yuv420(y,cb,cr,frame_number)

class H264PredictiveEncoder(H264Encoder):
    """Stateful, one-reference H.264 P-skip + PCM encoder.

    Deterministic exact YUV420 reconstruction; periodically inserts IDRs.
    For visual material whose pixels are locally stable, P pictures can be
    much smaller than Step 4's unconditional full-frame I_PCM.
    """
    def __init__(self, width:int, height:int, fps:int=30, keyframe_interval:int=16):
        super().__init__(width,height,fps)
        if not isinstance(keyframe_interval,int) or not 1 <= keyframe_interval <= 16:
            raise ValueError('keyframe_interval must be between 1 and 16')
        self.keyframe_interval=keyframe_interval
        self.previous=None
        self.next_index=0

    def encode_frame(self,rgb:bytes) -> tuple[bytes,bool]:
        planes=rgb_to_yuv420(rgb,self.width,self.height)
        y,cb,cr,_,_=planes
        index=self.next_index
        key=(index%self.keyframe_interval==0)
        if key:
            encoded=self.encode_yuv420(y,cb,cr,index)
            self.last_key=index
        else:
            py,pc,pr=self.previous
            encoded=self.encode_p_skip_pcm(y,cb,cr,py,pc,pr,index-self.last_key)   # frame_num counts from the last keyframe
        self.previous=(y,cb,cr)
        self.next_index+=1
        return encoded,key

