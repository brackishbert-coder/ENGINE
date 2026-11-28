# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""One engine, one command. `python -m pawne_engine COMMAND ...`; every command takes --help.

read        a picture to a structure (the doodle interpreter)                 pawne_engine.doodle_reader
compose     music from a seed, or from a structure                           pawne_engine.music
remix       a song whole, remixed, or both, in an electronic style           pawne_engine.remix
dimensions  Life in N dimensions, as numbers and as sound                    pawne_engine.dimensions
map         walk a map and hear it (a map file, or a drawn page turned into a map)  pawne_engine.mapping
film        the whole music video: song (or none), pages, theme pictures     pawne_engine.pipeline
render      the bare MP4 writer for a director script of your own            pawne_engine.cli
modules     list the swappable pieces (readers, annotators, styles, directors)
audit       scan the engine's source for absolute paths and personal names (the sellable check)
check       verify this computer can run the engine
"""
import runpy, sys

COMMANDS = {"read": "pawne_engine.doodle_reader", "compose": "pawne_engine.music", "remix": "pawne_engine.remix",
            "dimensions": "pawne_engine.dimensions", "map": "pawne_engine.mapping", "film": "pawne_engine.pipeline"}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__); return 0
    cmd, rest = argv[0], argv[1:]
    if cmd in COMMANDS:
        sys.argv = [COMMANDS[cmd]] + rest
        runpy.run_module(COMMANDS[cmd], run_name="__main__"); return 0
    if cmd == "render":
        from .cli import entry
        return entry(rest)
    if cmd == "check":
        from .cli import entry
        return entry(["--check"])
    if cmd == "modules":
        from .modules import names, KINDS, load_plugin
        for p in [r for r in rest if r.endswith(".py")]:
            load_plugin(p)
        for k in KINDS:
            print(f"{k:10s}", ", ".join(names(k)))
        return 0
    if cmd == "audit":
        from .audit import audit
        hits = audit()
        for f, n, what in hits:
            print(f"{f}:{n}  {what}")
        print(f"{len(hits)} finding(s)" if hits else "clean: no absolute paths and no personal names in the engine's source")
        return 1 if hits else 0
    print(f"unknown command {cmd!r}\n"); print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
