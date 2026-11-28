"""Bounded actual simulator run, same seed as upstream, record real tell/learn events."""
from pathlib import Path
from learning.patch import patch_learning
import os, sys, shutil, subprocess, json
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'review'/'learning_live'; SRC=DEST/'runtime'; SRC.mkdir(parents=True,exist_ok=True)
UP=ROOT/'upstream/film/ep2'
for name in ('gen_script.py','tts.py','grammar.py','grammar_001.bnf','town.py'):
    shutil.copy2(UP/name,SRC/name)
file=SRC/'town.py';file.write_text(file.read_text().replace('pawnee/main_street.json',str(ROOT/'upstream/pawnee/main_street.json')))
(SRC/'espeakng_loader.py').write_text('def get_library_path(): return "/usr/lib/x86_64-linux-gnu/libespeak.so.1"\ndef get_data_path(): return "/usr/lib/x86_64-linux-gnu"\n')
patch_learning(UP/'sim2.py',SRC/'sim2.py')
file=SRC/'sim2.py';s=file.read_text().replace('sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parent), str(__import__("pathlib").Path(__file__).resolve().parent.parent)]','sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parent)]').replace('T_SIM = 1200.0','T_SIM = 130.0');file.write_text(s)
env=os.environ.copy();env.update(PYTHONPATH=str(ROOT)+os.pathsep+str(SRC),PAWNE_ENABLE_LIVE='1',PAWNE_EVENT_OUTPUT=str(DEST/'live_events.json'))
r=subprocess.run([sys.executable,'sim2.py','.55','.15','22','.55'],cwd=SRC,env=env,capture_output=True,text=True,timeout=115)
(DEST/'simulator_log.txt').write_text('exit '+str(r.returncode)+'\n'+r.stdout+'\nSTDERR\n'+r.stderr)
if r.returncode:raise RuntimeError(r.stderr[-2500:])
data=json.loads((DEST/'live_events.json').read_text())
ev=data['grammar_learning']['events']
assert len(data['meetings'])>0 and len(ev)>0
assert not data['world_additions']
assert len(data['participation']['unresolved'])==len(data['meetings'])
assert all(x['learned_delta']==([x['rule']] if x['reported_learned'] else []) for x in ev)
print('SIMULATOR VERIFIED:',len(data['meetings']),'real meetings,',len(ev),'actual grammar exchange witnesses,',sum(x['reported_learned'] for x in ev),'rules learned; 0 automatic world additions')
