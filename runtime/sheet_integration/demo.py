"""Actual Pawn-E host meeting + elected sheet plan + original Director GIF."""
from pathlib import Path
import json
from PIL import Image
from engine.image_readers import observe,starter_readers
from engine.director_adapter import plan_observation,render_plan
from sheet_integration.host import SheetLivePawnE
from sheet_integration.visualize import overlay_plan
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'review'/'sheet_live'

def run():
    OUT.mkdir(parents=True,exist_ok=True)
    # Synthetic image is examined ONLY by the private reader; never emitted.
    from PIL import ImageDraw
    im=Image.new('RGB',(64,64),'white');d=ImageDraw.Draw(im);d.ellipse((10,10,49,49),outline='black',width=4)
    readings=observe({'synthetic':im},starter_readers())
    reader=next(r for r in readings if r.startswith('topology.'))
    host=SheetLivePawnE(observations=readings,
              selections={'0':{'reader_id':reader,'state_id':'synthetic','interpretation_id':'sample-author'}})
    host.encounter(conversation_index=0,time=12.5,pair=(0,1),location='City Square',midpoint=(1200,1800))
    proof=host.export();(OUT/'live_encounter.json').write_text(json.dumps(proof,indent=2))
    assert len(proof['sheet_engine']['plans'])==1 and len(proof['participation']['unresolved'])==1
    plan=plan_observation(reader,'synthetic',readings[reader]['synthetic'],interpretation_id='sample-author')
    render_plan(plan,OUT/'doodle_director.gif')
    # The on-map view is a deliberately selected REVIEW example, not auto-adoption.
    # The original town.py is executed from a local copy with ONLY its data-file
    # path redirected; no edits to upstream and no input art in the render path.
    import importlib.util
    upstream=ROOT/'upstream'/'film'/'ep2'/'town.py'
    local=OUT/'town_for_review.py'
    local.write_text(upstream.read_text().replace(
        'pawnee/main_street.json',
        str(ROOT/'upstream'/'pawnee'/'main_street.json')))
    spec=importlib.util.spec_from_file_location('review_town',local)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    original=module.static_map()
    original.save(OUT/'unmodified_town.png')
    # For review ONLY: explicit human-supplied selection, not an automatic
    # interaction outcome or a change to the host's original live town state.
    overlay_plan(OUT/'unmodified_town.png',plan,OUT/'review_only_selected_ink.png',anchor=(1200,1800))
    (OUT/'selected_plan.json').write_text(json.dumps(plan.document(),indent=2))
    print('Review created: host offer remains unresolved; added ink is a labeled review-only hypothetical.')

if __name__=='__main__':run()
