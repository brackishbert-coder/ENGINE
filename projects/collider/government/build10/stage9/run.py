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
    t=t.replace('from integration.host import LivePawnE as _PawnEHost','from stage9.recursive import RecursiveHost\nfrom functools import partial\n_PawnEHost = partial(RecursiveHost, (3, 5, 17), obstruct=_pawne_os.environ.get("PAWNE_OBSTRUCT") == "1")')
    t=t.replace('    __import__("pathlib").Path(_pawne_os.environ["PAWNE_KERNEL_OUTPUT"])', '    for _event in _pawne_host.kernels.events:\n        for _shape in _event["geometry"]:\n            _pawne_host.onion.translate(_shape["pts"], {"kind":"machine", "offer_id":_event["offer_id"], "identity":_event["identity"], "shape":_shape["name"]})\n    _pawne_host.save(_pawne_os.environ["PAWNE_EVENT_OUTPUT"])\n    __import__("pathlib").Path(_pawne_os.environ["PAWNE_KERNEL_OUTPUT"])')
    anchor='o = RNG.choice([a for a in A if a is not s])'
    assert t.count(anchor)==1
    t=t.replace(anchor,anchor+'\n            if _pawne_host is not None: o = _pawne_host.seek(s, A, K, globals().get("t", 0.0))')
    anchor='        if ok:\n            K[b].add(rule)'
    assert t.count(anchor)==1
    t=t.replace(anchor, '        if _pawne_host is not None:\n            delivered = _pawne_host.transmit(a, b, rule, K, set().union(*K), t + tt)\n            ok = ok and delivered\n            _pawne_host.outcome(ok)\n'+anchor)
    p.write_text(t)
    tape=ROOT/'stage2/demo_choices.json'; env=os.environ.copy(); env.update(PYTHONPATH=str(ROOT)+os.pathsep+str(d),PAWNE_ENABLE_LIVE='1',PAWNE_CHOICE_TAPE='',PAWNE_EVENT_OUTPUT=str(ROOT/'stage9/live.json'),PAWNE_KERNEL_OUTPUT=str(ROOT/'stage9/kernel_events.json'))
    r=subprocess.run([sys.executable,'sim2.py','.55','.15','22','.55'],cwd=d,env=env,capture_output=True,text=True,timeout=300)
    (ROOT/'stage9/run.log').write_text(r.stdout+'\nSTDERR:\n'+r.stderr); r.check_returncode()
if __name__=='__main__':main()
