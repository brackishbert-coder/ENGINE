# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Run the Pawn-E government with a story as its input.
  python3 -m pawne_engine.story_input.run --build BUILD10_DIR --sim SIM_SOURCE_DIR --story story.txt --seconds 1488 --out record.json
BUILD10_DIR is the unpacked Pawn-E Build 10 (its Python packages); SIM_SOURCE_DIR holds the simulator's own files (sim2_stage9_base.py, gen_script.py,
grammar.py, grammar_001.bnf, town.py, tts.py). The grammar is used exactly as written. The simulator copy is patched to add the story; the
simulator itself is not changed in any other way."""
import argparse, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from .patch import patch_text


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--sim", required=True); ap.add_argument("--story", required=True)
    ap.add_argument("--seconds", type=float, default=1200.0); ap.add_argument("--out", required=True); ap.add_argument("--pickle", default=None)
    ap.add_argument("--args", default=".55 .15 22 .55"); a = ap.parse_args()
    root = Path(__file__).resolve().parents[2]; sim = Path(a.sim).resolve(); build = Path(a.build).resolve(); out = Path(a.out).resolve()
    work = Path(tempfile.mkdtemp(prefix="pawne_story_"))
    for n in ("gen_script.py", "grammar.py", "grammar_001.bnf", "town.py", "tts.py"):
        shutil.copy2(sim / n, work / n)
    text = (sim / "sim2_stage9_base.py").read_text(encoding="utf-8")
    text, n = re.subn(r"T_SIM = [0-9.]+", f"T_SIM = {a.seconds}", text, count=1); assert n == 1, "could not set the duration"
    (work / "sim2.py").write_text(patch_text(text), encoding="utf-8")
    env = os.environ.copy()
    env.update(PYTHONPATH=os.pathsep.join([str(build), str(work), str(root)]), PAWNE_ENABLE_LIVE="1", PAWNE_MAIN_STREET=str(build / "upstream/pawnee/main_street.json"), PAWNE_CHOICE_TAPE="", PAWNE_STORY_TEXT=str(Path(a.story).resolve()),
               PAWNE_EVENT_OUTPUT=str(out), PAWNE_KERNEL_OUTPUT=str(out) + ".kernel.json")
    r = subprocess.run([sys.executable, "sim2.py", *a.args.split(), "--save"], cwd=work, env=env, capture_output=True, text=True)
    sys.stdout.write(r.stdout[-1500:]); sys.stderr.write(r.stderr[-1500:])
    if a.pickle and (work / "sim2.pkl").exists():
        shutil.copy2(work / "sim2.pkl", a.pickle)
    shutil.rmtree(work, ignore_errors=True)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
