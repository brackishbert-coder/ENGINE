"""Draw a verified real-simulator town addition on original town.py map."""
from pathlib import Path
import importlib.util,json
from integration.renderer import draw_pawne
ROOT=Path(__file__).resolve().parents[1]
UP=ROOT/'upstream/film/ep2'
src=(UP/'town.py').read_text().replace('/home/claude/pawnee/main_street.json',str(ROOT/'upstream/pawnee/main_street.json'))
p=ROOT/'output/_town_real.py';p.write_text(src)
try:
 spec=importlib.util.spec_from_file_location('_town_real',p)
 T=importlib.util.module_from_spec(spec);spec.loader.exec_module(T)
finally:p.unlink(missing_ok=True)
ledger=json.loads((ROOT/'output/smoke_live_choice_events.json').read_text())
source=T.static_map()
for t, name in [(20,'verified_live_town_effect.png'),(60,'verified_live_town_expired.png')]:
 rendered=draw_pawne(source,ledger,time=t)
 rendered.crop((1060,1650,1970,2450)).save(ROOT/'output'/name)
print('Created real-simulation evidence frames at t=20 and t=60')
