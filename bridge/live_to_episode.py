"""Link actual witnessed grammar learning to voiced episode review footage.
Witness truth and authored commentary remain explicitly distinct.
No private source images are accepted as render assets.
"""
from __future__ import annotations
import json,hashlib,subprocess,shutil,argparse,sys,re
from pathlib import Path

TAGS={0:'#io+',1:'#io-',2:'#ONE',3:'#ZRO',4:'#TRASH'}
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load_events(path):
    data=json.loads(Path(path).read_text())
    events=data['grammar_learning']['events']; meetings={x['conversation_index']:x for x in data['meetings']}
    for e in events:
        assert e['conversation_index'] in meetings
        assert e['teller'] in TAGS and e['listener'] in TAGS
        assert e['learned_delta']==([e['rule']] if e['reported_learned'] else [])
        assert set(e['after'])-set(e['before'])==set(e['learned_delta'])
    return data,events,meetings

def witnessed_cues(data,events,meetings,*,max_cues=12):
    """Author explanatory speech *about* actual events, not fabricated speaker lines."""
    out=[]
    for e in events[:max_cues]:
        place=meetings[e['conversation_index']]['place']
        learned='learned' if e['reported_learned'] else 'did not learn'
        text=f"In {place}, {TAGS[e['teller']]} offered rule {e['rule']} to {TAGS[e['listener']]}. The listener {learned} it."
        out.append({'source_kind':'witness-based newly authored commentary','meeting':e['conversation_index'],
                    'source_time':e['time'],'teller':e['teller'],'listener':e['listener'],
                    'rule':e['rule'],'learning':bool(e['reported_learned']),
                    'text':text,'witness_sha256':hashlib.sha256(json.dumps(e,sort_keys=True).encode()).hexdigest()})
    return out

def timeline(cues,seconds=36):
    if not cues: return []
    # Keeps chronological order of the witnessed talk, and does not imply the artificial
    # voice timing is native to the simulator.
    n=len(cues);slot=seconds/n
    return [dict(c, start=round(i*slot,3),duration=round(slot,3)) for i,c in enumerate(cues)]

def _run(cmd):
    result=subprocess.run([str(i) for i in cmd],capture_output=True,text=True)
    if result.returncode:raise RuntimeError((result.stderr or result.stdout)[-3000:])
    return result

def create_review(events_file,base_film,out,*,seconds=36,max_cues=4,encode=True):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    data,ev,meetings=load_events(events_file)
    cues=timeline(witnessed_cues(data,ev,meetings,max_cues=max_cues),seconds)
    if not cues:raise ValueError('No genuine learning witnesses available')
    manifest={'format':'pawne.production-bridge.v1','role':'independently synthesized reviewer, not a Pawn-E character',
              'witness_input_sha256':digest(events_file),'source_film_sha256':digest(base_film),
              'provenance':'Build 1 actual rule-exchange events + Build 2 video/audio producer',
              'cues':cues,'narration_is_original_character_dialogue':False,
              'input_source_art_images':[],'unresolved_meetings':len(data['participation']['unresolved']),
              'automatic_world_changes':len(data['world_additions']),
              'image_source_inclusion':False,'duration_seconds':seconds}
    (out/'bridge_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    if not encode:return manifest
    if not shutil.which('espeak') or not shutil.which('ffmpeg'):
        raise RuntimeError('espeak and ffmpeg are needed to render')
    wavs=[]
    for i,c in enumerate(cues):
        p=out/f'cue_{i:02}.wav'
        _run(['espeak','-v','en-us','-s','198','-p','48','-w',p,c['text']]);wavs.append(p)
    # New output is an independent review narration; the original episode remains
    # visible as a source-of-evidence backdrop, not a newly simulated episode.
    filters=['[0:v]fps=6,scale=640:426,format=yuv420p[v]']
    for i,c in enumerate(cues):
        idx=i+1;ms=round(c['start']*1000)
        filters.append(f'[{idx}:a]atrim=duration={c["duration"]},asetpts=PTS-STARTPTS,adelay={ms}|{ms}[a{i}]')
    labels=''.join(f'[a{i}]' for i in range(len(cues)))
    filters.append(f'{labels}amix=inputs={len(cues)}:duration=longest:normalize=0,apad=pad_dur={seconds},atrim=duration={seconds}[audio]')
    output=out/'learned_events_review.mp4'
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-stream_loop','-1','-i',base_film]
    for w in wavs:cmd+=['-i',w]
    cmd+=['-filter_complex',';'.join(filters),'-map','[v]','-map','[audio]','-t',seconds,'-c:v','libx264','-preset','ultrafast','-crf','32','-pix_fmt','yuv420p','-c:a','aac','-b:a','80k','-movflags','+faststart',output]
    _run(cmd)
    result=json.loads(_run(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_type','-of','json',output]).stdout)
    manifest['output_mp4']=output.name;manifest['output_probe']=result
    (out/'bridge_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--events',type=Path,default=Path(__file__).resolve().parents[1]/'runtime/review/learning_live/live_events.json')
    p.add_argument('--film',type=Path,default=Path(__file__).resolve().parents[1]/'episode/assets/base_episode_24m48s.mp4')
    p.add_argument('--out',type=Path,default=Path('review/bridge_demo'))
    p.add_argument('--seconds',type=int,default=36)
    p.add_argument('--max-cues',type=int,default=4)
    p.add_argument('--manifest-only',action='store_true')
    args=p.parse_args()
    print(json.dumps(create_review(args.events,args.film,args.out,seconds=args.seconds,max_cues=args.max_cues,encode=not args.manifest_only),indent=2))
if __name__=='__main__':main()
