from pathlib import Path
from integration.host import replay_original_lines
ROOT=Path(__file__).resolve().parents[1]
host=replay_original_lines(ROOT/'upstream/film/ep2/lines.json')
host.save(ROOT/'output/official_meetings_unresolved.json')
print('official meetings:',len(host.meetings),'open offers:',len(host.space.pending))
