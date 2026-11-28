"""Command line:  python3 -m pawne_engine.wave [config.json] [--set key=value ...]

Examples
  python3 -m pawne_engine.wave
  python3 -m pawne_engine.wave configs/default.json
  python3 -m pawne_engine.wave --set dims=4 --set modes=[1,2,3,5] --set freqs_hz=[.5,.7,1,1.4] \
      --set amps=[1,.8,.6,.5] --set ratios=[1,1.25,1.5,2] --set basename=four_d
  python3 -m pawne_engine.wave --print-config      (prints every input with its value)
  python3 -m pawne_engine.wave --director my_toolkit.py   (draw with your own toolkit; default is the Doodle Director)
"""
import json
import sys

from .config import load
from .render import run


def main(argv):
    path, overrides, show, toolkit = None, {}, False, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--set":
            k, v = argv[i + 1].split("=", 1)
            try:
                overrides[k] = json.loads(v)
            except json.JSONDecodeError:
                overrides[k] = v
            i += 2
            continue
        if a == "--director":
            toolkit = argv[i + 1]
            i += 2
            continue
        if a == "--print-config":
            show = True
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            path = a
        i += 1
    cfg = load(path, overrides)
    if show:
        print(json.dumps(cfg.to_dict(), indent=1))
        return 0
    report = run(cfg, toolkit=toolkit)
    return 0 if all(report["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
