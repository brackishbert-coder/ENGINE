"""Run a bounded copy of actual sim2 with the Sheet Engine host enabled.

Does not edit upstream. Private art is never used. A synthetic numeric
observation is explicitly selected at the first real meeting.
"""
from pathlib import Path
from sheet_integration.patch import patch_sheet
import os,sys,shutil,json,subprocess
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'review'/'sheet_live'
DIR=OUT/'smoke_source';DIR.mkdir(parents=True,exist_ok=True)
UP=ROOT/'upstream/film/ep2'
for name in ('gen_script.py','tts.py','grammar.py','grammar_001.bnf','town.py'):
    shutil.copy2(UP/name, DIR/name)
p=DIR/'town.py';p.write_text(p.read_text().replace('pawnee/main_street.json',str(ROOT/'upstream/pawnee/main_street.json')))
(DIR/'espeakng_loader.py').write_text('def get_library_path(): return "/usr/lib/x86_64-linux-gnu/libespeak.so.1"\ndef get_data_path(): return "/usr/lib/x86_64-linux-gnu"\n')
p=patch_sheet(UP/'sim2.py',DIR/'sim2.py')
s=p.read_text().replace('sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parent), str(__import__("pathlib").Path(__file__).resolve().parent.parent)]','sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parent)]')
s=s.replace('T_SIM = 1200.0','T_SIM = 130.0')
p.write_text(s)
readings={'topology.synthetic':{'sample':[1,1]}}
choices={'0':{'reader_id':'topology.synthetic','state_id':'sample','interpretation_id':'sample-test-author'}}
(OUT/'synthetic_observations.json').write_text(json.dumps(readings,indent=2))
(OUT/'selected_meetings.json').write_text(json.dumps(choices,indent=2))
env=os.environ.copy();env['PYTHONPATH']=str(ROOT)+os.pathsep+str(DIR)
env['PAWNE_ENABLE_LIVE']='1';env['PAWNE_EVENT_OUTPUT']=str(OUT/'actual_simulator_events.json')
env['PAWNE_SHEET_OBSERVATIONS']=str(OUT/'synthetic_observations.json')
env['PAWNE_SHEET_SELECTIONS']=str(OUT/'selected_meetings.json')
command=[sys.executable,'sim2.py','.55','.15','22','.55']
result=subprocess.run(command,cwd=DIR,env=env,capture_output=True,text=True,timeout=115)
(OUT/'actual_simulator_log.txt').write_text('exit '+str(result.returncode)+'\n'+result.stdout+'\nSTDERR\n'+result.stderr)
if result.returncode:raise RuntimeError(result.stderr[-1200:])
d=json.loads((OUT/'actual_simulator_events.json').read_text())
assert len(d['meetings'])>0 and len(d['sheet_engine']['plans'])==1,(len(d['meetings']),len(d['sheet_engine']['plans']))
assert len(d['participation']['unresolved'])==len(d['meetings'])
assert not d['world_additions']
print('Actual simulator:',len(d['meetings']),'meetings;',len(d['sheet_engine']['plans']),'selected sheet plan;',len(d['participation']['unresolved']),'unresolved offers; 0 automatic world additions')
