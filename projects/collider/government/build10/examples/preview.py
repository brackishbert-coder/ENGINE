"""Real town.py map with a live explicit choice, no invented upstream conversation."""
import sys,importlib.util
from pathlib import Path
from PIL import Image,ImageDraw
from integration.host import LivePawnE
ROOT=Path(__file__).resolve().parents[1]
UP=ROOT/'upstream/film/ep2'
# town.py hardcodes /home/claude/pawnee, redirected in memory in this preview copy only.
source=(UP/'town.py').read_text().replace('/home/claude/pawnee/main_street.json',str(ROOT/'upstream/pawnee/main_street.json'))
module=UP/'_town_preview_local.py';module.write_text(source)
try:
 spec=importlib.util.spec_from_file_location('_town_preview_local',module)
 T=importlib.util.module_from_spec(spec);spec.loader.exec_module(T)
finally:module.unlink(missing_ok=True)
p=next(p for p in T.PLACES if p['name']=='City Square')
# The following is a named SAMPLE PLAYER ACTION, NOT inferred from any media.
tape={'0':{'occupant':'example-participant','public_slot':2,'outcome':'redirect','target':'path',
 'town_addition':{'id':'example-branch-001','kind':'branch','duration':120}}}
host=LivePawnE(choices=tape)
host.encounter(conversation_index=0,time=100,pair=(0,1),location=p['name'],midpoint=(p['x'],p['y']))
im=T.static_map();d=ImageDraw.Draw(im)
from integration.renderer import draw_pawne
out=draw_pawne(im,host.export(),time=110)
(ROOT/'output').mkdir(exist_ok=True)
out.crop((790,1550,1650,2300)).resize((860,750)).save(ROOT/'output/actual_town_world_change.png')
host.save(ROOT/'output/example_live_choice.json')
print('world additions:',len(host.snapshot(110)['world_additions']))
