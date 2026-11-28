"""Produce a COPY of the actual simulator with SheetLivePawnE attached."""
from pathlib import Path
from integration.patch import patch

def patch_sheet(source,destination):
    p=patch(source,destination)
    code=p.read_text()
    target='from integration.host import LivePawnE as _PawnEHost'
    if code.count(target)!=1:raise RuntimeError('base host hook not found')
    p.write_text(code.replace(target,'from sheet_integration.host import SheetLivePawnE as _PawnEHost'))
    return p
