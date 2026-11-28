"""Command line:  python3 -m wave_engine [config.json] [--set key=value ...]

Examples
  python3 -m wave_engine
  python3 -m wave_engine configs/default.json
  python3 -m wave_engine --set dims=4 --set modes=[1,2,3,5] --set freqs_hz=[.5,.7,1,1.4] \
      --set amps=[1,.8,.6,.5] --set ratios=[1,1.25,1.5,2] --set basename=four_d
  python3 -m wave_engine --print-config      (prints every input with its value)
"""
import json
import sys

from .config import load
from .render import run


def main(argv):
    path, overrides, show = None, {}, False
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
    report = run(cfg)
    return 0 if all(report["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
