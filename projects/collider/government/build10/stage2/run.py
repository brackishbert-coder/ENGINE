"""Run the original live simulator with explicit demonstration choices."""
import os,sys,subprocess,json
from pathlib import Path
from integration.patch import patch
ROOT=Path(__file__).resolve().parents[1]
def main():
    # Reuse original smoke preparation, then run a separate copy with callbacks.
    subprocess.run([sys.executable,'-m','integration.smoke'],cwd=ROOT,check=True)
    d=ROOT/'output/smoke_source'; p=d/'sim2.py'; t=p.read_text()
    anchor='                if _pawne_host is not None:'
    assert t.count(anchor)==1
    t=t.replace(anchor,anchor+'\n                    if not hasattr(_pawne_host, "kernels"):\n                        from stage2.machines import Kernels\n                        _pawne_host.kernels = Kernels()\n                        _pawne_host.space.callbacks.update(_pawne_host.kernels.callbacks())',1)
    t+='\nif _pawne_host is not None and hasattr(_pawne_host, "kernels"):\n    __import__("pathlib").Path(_pawne_os.environ["PAWNE_KERNEL_OUTPUT"]).write_text(__import__("json").dumps(_pawne_host.kernels.events,indent=2))\n'
    p.write_text(t)
    tape=ROOT/'stage2/demo_choices.json'; env=os.environ.copy(); env.update(PYTHONPATH=str(ROOT)+os.pathsep+str(d),PAWNE_ENABLE_LIVE='1',PAWNE_CHOICE_TAPE=str(tape),PAWNE_EVENT_OUTPUT=str(ROOT/'stage2/live.json'),PAWNE_KERNEL_OUTPUT=str(ROOT/'stage2/kernel_events.json'))
    r=subprocess.run([sys.executable,'sim2.py','.55','.15','22','.55'],cwd=d,env=env,capture_output=True,text=True,timeout=110)
    (ROOT/'stage2/run.log').write_text(r.stdout+'\nSTDERR:\n'+r.stderr); r.check_returncode()
if __name__=='__main__':main()
