"""Run bounded real Pawn-E `sim2.py` in a disposable worktree."""
import os,sys,subprocess,shutil
from pathlib import Path
from integration.patch import patch
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'output/smoke_source'
DIR.mkdir(parents=True,exist_ok=True)
UP=ROOT/'upstream/film/ep2'
for n in ['gen_script.py','tts.py','grammar.py','grammar_001.bnf','town.py']:
 shutil.copy2(UP/n,DIR/n)
# This smoke-only local copy resolves original dependencies and shortens duration.
text=(DIR/'town.py').read_text().replace('pawnee/main_street.json',str(ROOT/'upstream/pawnee/main_street.json'))
(DIR/'town.py').write_text(text)
(DIR/'espeakng_loader.py').write_text('def get_library_path(): return "/usr/lib/x86_64-linux-gnu/libespeak.so.1"\ndef get_data_path(): return "/usr/lib/x86_64-linux-gnu"\n')
sim=patch(UP/'sim2.py',DIR/'sim2.py')
sim_text=sim.read_text().replace('sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parent), str(__import__("pathlib").Path(__file__).resolve().parent.parent)]','sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parent)]')
sim_text=sim_text.replace('T_SIM = 1200.0','T_SIM = 130.0')
sim.write_text(sim_text)
env=os.environ.copy();env['PYTHONPATH']=str(ROOT)+os.pathsep+str(DIR);env['PAWNE_ENABLE_LIVE']='1';env['PAWNE_EVENT_OUTPUT']=str(ROOT/'output/smoke_live_events.json')
command=[sys.executable,'sim2.py','.55','.15','22','.55']
result=subprocess.run(command,cwd=DIR,env=env,capture_output=True,text=True,timeout=110)
(ROOT/'output/smoke_run_log.txt').write_text('COMMAND: '+str(command)+'\n'+result.stdout+'\nSTDERR:\n'+result.stderr)
print('exit code',result.returncode,'output',result.stdout[-500:],'stderr',result.stderr[-500:])
if result.returncode:raise RuntimeError('real simulator smoke test failed')
