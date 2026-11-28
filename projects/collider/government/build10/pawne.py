"""Pawn-E unified assembly entrypoint; safe defaults, zero automatic choices."""
import argparse,json,subprocess,sys,tempfile
from pathlib import Path
from assembly import PawnEAssembly
from integration.patch import patch
ROOT=Path(__file__).resolve().parent

def main():
 p=argparse.ArgumentParser(description='Pawn-E: instantiated core + passive heuristics')
 p.add_argument('command',choices=('verify','inspect','demo','patch-simulator','audit'))
 p.add_argument('--dest',help='destination for patched copy of sim2.py')
 a=p.parse_args()
 if a.command=='verify':
  proc=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT)
  if proc.returncode:raise SystemExit(proc.returncode)
  from assembly.audit import audit
  info=audit(); print(json.dumps(info,indent=2))
  if not info['source_integrity_ok']:raise SystemExit(2)
 elif a.command=='inspect':
  x=PawnEAssembly();print(json.dumps({'axioms':len(x.axioms.entries()),'heuristics':len(x.heuristics.view()),'source_gaps':x.axioms.completion_report(),'machine_identities':list(x.host.space.initial_slots.values()),'open_offers':len(x.host.space.pending)},indent=2))
 elif a.command=='demo':
  x=PawnEAssembly();x.host.encounter(conversation_index=0,time=12.5,pair=(0,1),location='City Square',midpoint=(1250,1700)); out=ROOT/'output'/'unresolved_assembly.json';out.parent.mkdir(exist_ok=True);out.write_text(json.dumps(x.export(),indent=2));print('Wrote',out,'; no auto choice, no swap, no new geometry')
 elif a.command=='patch-simulator':
  if not a.dest:p.error('--dest required; original source will never be overwritten')
  source=ROOT/'upstream/film/ep2/sim2.py';dest=Path(a.dest).resolve()
  if source.resolve()==dest:p.error('refusing to overwrite original sim2.py')
  print(patch(source,dest))
 elif a.command=='audit':
  from assembly.audit import audit
  print(json.dumps(audit(),indent=2))
if __name__=='__main__':main()
