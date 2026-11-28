from pathlib import Path
import subprocess,os,time
O=Path(__file__).resolve().parent;cwd=str(Path(__file__).resolve().parents[2]/'engine_mp4')
for k in range(31):
 p=O/f'low{k:02d}.mp4'
 if p.exists() and p.stat().st_size>1000:continue
 e=os.environ.copy();e['PAWNE_SEGMENT']=str(k);e['PYTHONPATH']=cwd+':'+str(O)
 r=subprocess.run(['python','run_engine.py','--director-script',str(O/'director_input.py'),'--output',str(p),'--fps','2','--width','240','--height','160','--channels','1','--max-sfb','1'],cwd=cwd,env=e,capture_output=True,text=True,timeout=35)
 if r.returncode:print('FAILED',k,r.stderr,flush=True);break
 print('OK',k,p.stat().st_size,flush=True)
