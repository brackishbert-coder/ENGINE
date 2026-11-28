"""Read-only, independent Step 7 QA on a produced MP4. FFmpeg is ONLY a test decoder.
Run: python quality_audit.py path/to/video.mp4 --out report.json
"""
import argparse, json, subprocess, math, shutil, struct
from pathlib import Path

def run(args, binary=False):
    p=subprocess.run(args,capture_output=True,timeout=60)
    if p.returncode: raise RuntimeError(f'{args[0]} returned {p.returncode}: {p.stderr.decode(errors="replace")[-1000:]}')
    return p.stdout if binary else p.stdout.decode()

def audit(path, report):
    metadata=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))
    streams=metadata['streams']; video=next((x for x in streams if x['codec_type']=='video'),None); audio=next((x for x in streams if x['codec_type']=='audio'),None)
    if not video or not audio: raise AssertionError('Two tracks required')
    width=int(video['width']); height=int(video['height'])
    rate=video['r_frame_rate'].split('/'); fps=float(rate[0])/float(rate[1]); frames=int(video.get('nb_frames',0))
    video_duration=float(video['duration']); audio_duration=float(audio['duration']); total=float(metadata['format']['duration'])
    errors=[]; passes=[]
    def check(label,good): (passes if good else errors).append(label)
    check('video H.264',video['codec_name']=='h264')
    check('audio AAC-LC',audio['codec_name']=='aac' and audio.get('profile')=='LC')
    check('native video resolution >= 720x480',width>=720 and height>=480)
    check('frame-rate >= 12 FPS',fps>=12)
    check('video sample count agrees with duration',abs(frames/fps-video_duration)<1/fps+1e-3)
    check('A/V track duration delta <= 1 frame',abs(video_duration-audio_duration)<=1/fps+1e-3)
    # Actual decode of every frame - independent of the homebrew encoder.
    raw=run(['ffmpeg','-hide_banner','-loglevel','error','-i',str(path),'-map','0:v:0','-f','rawvideo','-pix_fmt','rgb24','-vsync','0','-'],True)
    decoded_video=len(raw)//(width*height*3)
    check('all frames decode',decoded_video==frames and len(raw)==decoded_video*width*height*3)
    # Decode audio and check it is non-silent, non-clipping.
    pcm=run(['ffmpeg','-hide_banner','-loglevel','error','-i',str(path),'-map','0:a:0','-f','f32le','-ac','2','-ar','48000','-'],True)
    samples=len(pcm)//4; values=struct.unpack('<'+str(samples)+'f',pcm)
    rms=math.sqrt(sum(x*x for x in values)/max(1,samples)); peak=max(map(abs,values),default=0)
    check('non-silent decoded audio',rms>0.0001)
    check('no decoded audio clipping',peak<0.9999)
    # Prove seeking gives a decodable frame at the middle.
    seek=run(['ffmpeg','-hide_banner','-loglevel','error','-ss',str(round(total/2,3)),'-i',str(path),'-frames:v','1','-f','image2pipe','-vcodec','png','-'],True)
    check('midpoint seek decodes PNG',seek.startswith(b'\x89PNG\r\n\x1a\n'))
    result={'source':str(path),'video':{'codec':video['codec_name'],'resolution':[width,height],'fps':fps,'frames_declared':frames,'frames_decoded':decoded_video,'duration_seconds':video_duration},'audio':{'codec':audio['codec_name'],'profile':audio.get('profile'),'sample_rate':audio.get('sample_rate'),'channels':audio.get('channels'),'duration_seconds':audio_duration,'decoded_rms':rms,'decoded_peak':peak},'container':{'duration_seconds':total,'bytes':int(metadata['format']['size'])},'passed_checks':passes,'failed_checks':errors,'pass':not errors}
    Path(report).write_text(json.dumps(result,indent=2)+'\n')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('video');parser.add_argument('--out',default='quality_report.json');a=parser.parse_args()
    result=audit(Path(a.video),Path(a.out));print(json.dumps({'pass':result['pass'],'passed':len(result['passed_checks']),'failed':result['failed_checks'],'report':a.out},indent=2))
    raise SystemExit(0 if result['pass'] else 1)
