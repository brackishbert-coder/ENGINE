"""Patch a COPY of official sim2.py to call LivePawnE at its real meeting boundary."""
from pathlib import Path

def patch(source, destination):
    text=Path(source).read_text(encoding='utf-8')
    anchor='                convos.append(lock)'
    if text.count(anchor)!=1:raise ValueError('unexpected upstream simulator layout; refusing patch')
    # Sim2 is kept unchanged in upstream/. Output belongs in external destination.
    text=text.replace('import town as T','import town as T\nimport os as _pawne_os\nfrom integration.host import LivePawnE as _PawnEHost\n_pawne_host = _PawnEHost(choices=__import__("json").load(open(_pawne_os.environ["PAWNE_CHOICE_TAPE"])) if _pawne_os.environ.get("PAWNE_CHOICE_TAPE") else {}) if _pawne_os.environ.get("PAWNE_ENABLE_LIVE") == "1" else None',1)
    text=text.replace(anchor,anchor+'\n                if _pawne_host is not None:\n                    _pawne_host.encounter(conversation_index=len(convos)-1, time=t, pair=(i,j), location=P["name"], midpoint=lock["mid"])',1)
    text += '\nif _pawne_host is not None:\n    _pawne_host.save(_pawne_os.environ.get("PAWNE_EVENT_OUTPUT", "pawne-live-events.json"))\n'
    p=Path(destination);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf-8')
    return p
