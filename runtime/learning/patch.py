"""Conservative copy-only patch: original sim2.py learning remains unchanged."""
from pathlib import Path
from sheet_integration.patch import patch_sheet

def patch_learning(source,destination):
    result=patch_sheet(source,destination)
    code=result.read_text(encoding='utf-8')
    old='from sheet_integration.host import SheetLivePawnE as _PawnEHost'
    assert code.count(old)==1, 'Unexpected Sheet host signature'
    code=code.replace(old,'from learning.host import LearningWitnessHost as _PawnEHost')
    line='        add(a, disp, speech, "tell")'
    if code.count(line)!=1:raise ValueError('original tell loop changed; refusing patch')
    code=code.replace(line,line+'\n        _pawne_prior_knowledge = set(K[b])')
    line='        add(b, "if return 1" if ok else "if return 0", "if return " + ("one" if ok else "zero"), "learn" if ok else "nolearn", rule if ok else None)'
    if code.count(line)!=1:raise ValueError('original learning response changed; refusing patch')
    code=code.replace(line,line+"\n        if _pawne_host is not None:\n            _pawne_host.record_rule_exchange(\n                conversation_index=len(convos), when=t+tt, teller=a, listener=b,\n                rule=rule, before=_pawne_prior_knowledge, after=set(K[b]),\n                reported_learned=ok, told_text=disp)")
    result.write_text(code,encoding='utf-8')
    compile(code,str(result),'exec')
    return result
