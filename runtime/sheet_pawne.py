"""Stage Five: Pawn-E integration, standalone increment."""
import argparse, subprocess, sys, json
from pathlib import Path
from sheet_integration.patch import patch_sheet
from sheet_integration.demo import run
ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser(description="Number 5 Pawn-E Sheet integration")
    p.add_argument("command",choices=("verify","inspect","demo","patch-simulator"))
    p.add_argument("--dest",help="Destination for a patched copy of sim2.py")
    args=p.parse_args()
    if args.command=="verify":
        r=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],cwd=ROOT)
        raise SystemExit(r.returncode)
    if args.command=="inspect":
        from registry.book import Registry
        from engine.image_readers import starter_readers
        book=Registry.load(ROOT/"registry"/"axioms.json")
        print(json.dumps({"axioms":len(book.entries()),"reader_modules":[r.name for r in starter_readers()],"source_images_in_renderer":False,"source_simulator_preserved":True,"scope":"Number 5 integration only"},indent=2))
    if args.command=="demo":run()
    if args.command=="patch-simulator":
        if not args.dest:p.error("--dest required")
        src=ROOT/"upstream/film/ep2/sim2.py";dest=Path(args.dest).resolve()
        if src.resolve()==dest:p.error("cannot overwrite upstream sim2")
        print(patch_sheet(src,dest))

if __name__=="__main__":main()
