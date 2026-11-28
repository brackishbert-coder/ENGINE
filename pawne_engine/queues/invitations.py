# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Conflict invitations (D57, D58), through the package's participation space, unchanged, by a thin layer.
When a consumed building has several equally most-opposite partners, each of them gets an invitation: an offer in a participation space whose
three public slots are the object, the path and the inside, the offer appearing in the slot of the building's main machine. Each invited
building answers as its own occupant. CHOICE C30: a building accepts if nothing is placed inside it and it is not ringed, and defers otherwise;
the first that accepts is the partner; if none accepts, every offer stays open and nothing swaps. Precedent: when the same set of buildings
meets again, the one that accepted last time is asked first (the protocol the machines have worked out, kept in the record)."""
import os, sys


def _space_class():
    d = os.environ.get("PAWNE_PARTICIPATION")
    if d and d not in sys.path:
        sys.path.insert(0, d)
    from participation.space import ParticipationSpace, Choice                      # the package's own code
    return ParticipationSpace, Choice


class Invitations:
    def __init__(self, log):
        self.log = log; self.precedent = {}; self.history = []

    def resolve(self, t, consumed, tied, names, main_slot, willing):
        try:
            Space, Choice = _space_class()
        except Exception as exc:                                                    # no package: the conflict stays open, said plainly
            self.log("invitation unresolved", consumed=names[consumed], tied=[names[j] for j in tied], why=f"participation space not available: {exc}")
            return None
        key = tuple(sorted(tied)); order = sorted(tied, key=lambda j: (j != self.precedent.get(key), j))
        sp = Space(); sp.attach(); winner = None; answers = []
        for j in order:
            off = sp.offer(time=float(t), actor=names[consumed], public_slot=main_slot(j), action="swap", payload=f"consume:{names[consumed]}->{names[j]}")
            out = "accept" if (winner is None and willing(j)) else "defer"
            res = sp.choose(Choice(offer_id=off.id, occupant=names[j], outcome=out, note="answered by the building's own mixture"))
            answers.append({"building": names[j], "appeared_as": off.appeared_as, "outcome": out, "event_hash": res["record"].event_hash})
            if out == "accept":
                winner = j
        if winner is not None:
            self.precedent[key] = winner
        rec = {"t": round(t, 3), "consumed": names[consumed], "tied": [names[j] for j in tied], "answers": answers, "partner": names[winner] if winner is not None else None}
        self.history.append(rec); self.log("invitation", **rec)
        return winner
