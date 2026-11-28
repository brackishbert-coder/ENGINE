# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""What the screen says about the story, derived only from the government's own record (its exchanges, its remainder, and the story block
the run wrote). Nothing is decided here: it reports what each worker did with each fragment."""
import textwrap
from .fragments import ascii_text

G = (120, 255, 140); Y = (255, 206, 71); W = (230, 230, 230); R = (225, 85, 100); GR = (170, 180, 190)


def make_overlay(gov, tags, exchange_s=4.5, assemble_from=1388.0, cycle_s=3.0):
    st = gov["story"]; frs = {f["id"]: f for f in st["fragments"]}; ids = [f["id"] for f in st["fragments"]]; n = len(ids)
    ex = [e for e in gov["exchanges"] if e["teller"] < 5 and e["listener"] < 5]
    events = sorted(st["events"], key=lambda e: e["time"]); tag = lambda k: tags.get(k, f"w{k}")

    def reading(fid):
        f = frs[fid]
        if f["reading"] == "parses":
            return f"parses to <{f['candidates'][0][0]}>"
        if f["reading"] == "ambiguous":
            return "might fit " + " / ".join(f"<{r}> {s:.2f}" for r, s in f["candidates"][:3])
        return "outside the grammar"

    def what_listener_did(e, fid):
        for ev in events:
            if ev["fragment"] == fid and ev["worker"] == e["listener"] and ev["time"] >= e["time"] - 0.01:
                return (f"{tag(e['listener'])} placed it under <{ev['rule']}>" if ev["event"] == "bound"
                        else f"{tag(e['listener'])} left it in the remainder ({ev['kind']})")
        return None

    def final_state(fid):
        bound = [ev for ev in events if ev["fragment"] == fid and ev["event"] == "bound"]; left = [ev for ev in events if ev["fragment"] == fid and ev["event"] == "left"]
        if bound:
            return "placed under <" + bound[0]["rule"] + "> by " + ", ".join(sorted({tag(b["worker"]) for b in bound}))
        if left:
            return "in the remainder (" + ", ".join(sorted({ev["kind"] for ev in left})) + "), held by " + ", ".join(sorted({tag(ev["worker"]) for ev in left}))
        return "never told"

    def story(T):
        heard = set(); 
        for e in ex:
            if e["time"] <= T and e["delivered"] and e["rule"] in frs:
                heard.add(e["rule"])
        placed = {ev["fragment"] for ev in events if ev["time"] <= T and ev["event"] == "bound"}
        left = {ev["fragment"] for ev in events if ev["time"] <= T and ev["event"] == "left"} - placed
        counts = f"heard {len(heard)}/{n}  placed {len(placed)}  in the remainder {len(left)}"
        shown = next((e for e in ex if e["time"] <= T < e["time"] + exchange_s), None); lines = []
        if T >= assemble_from:
            fid = ids[int((T - assemble_from) / cycle_s) % n]
            lines = [(ascii_text(frs[fid]["text"]), Y)] + [(s, G) for s in textwrap.wrap(final_state(fid), 62)[:2]]
        elif shown is not None:
            how = "lost" if not shown["delivered"] else ("learned" if shown["learned"] else "not learned"); col = R if not shown["delivered"] else (G if shown["learned"] else Y)
            r = shown["rule"]
            if r in frs:
                lines = [(f"{tag(shown['teller'])} > {tag(shown['listener'])}   fragment {how}", col), (ascii_text(frs[r]["text"]), Y), (reading(r), W if frs[r]["reading"] != "outside" else GR)]
                did = what_listener_did(shown, r) if shown["learned"] else None
                if did:
                    lines.append((did, G))
            else:
                lines = [(f"{tag(shown['teller'])} > {tag(shown['listener'])}   grammar rule <{r}>   {how}", col)]
        else:
            lines = [("the workers hold their fragments and walk", GR)]
        return lines + [(counts, W)]

    story.final_state = final_state
    return story
