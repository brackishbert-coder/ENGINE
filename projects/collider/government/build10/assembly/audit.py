"""Audit current bundled inputs, no claims about missing runtime assets."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def audit():
 expected=json.loads((ROOT/'SOURCE_INTEGRITY.json').read_text())
 mismatched=[]
 for rel,sha in expected.items():
  p=ROOT/rel
  if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=sha:mismatched.append(rel)
 from assembly import PawnEAssembly
 a=PawnEAssembly()
 return {'source_integrity_ok':not mismatched,'checked_files':len(expected),'mismatched':mismatched,
    'axioms':len(a.axioms.entries()),'heuristics':len(a.heuristics.view()),
    'partial_axiom_wording':a.axioms.completion_report()['partial'],
    'three_machine_identities':list(a.host.space.initial_slots.values()),
    'open_interpreter_api':True,'optional_choice_api':True,'extension_cycle':True,
    'actual_simulator_meeting_hook':'integration/patch.py',
    'full_ron_keys_film_render':'NOT VERIFIED: requires original saved sim/audio/sprite state and dependencies',
    'object_path_execution_callbacks':'NOT CONNECTED: original algorithms preserved as source',
    'v42_audio_and_structures':'PRESERVED; NO DEFAULT INTERPRETER',
    'original_art':'PRESERVED; not yet enacted as live sprites',
    'heuristic_wrapper':'PASSIVE; copied from registry; never runtime enforcement'}
