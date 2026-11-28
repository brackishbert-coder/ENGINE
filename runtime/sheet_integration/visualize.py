"""Review original Pawn-E map + elected *new* ink, not the source drawing.

Only a plan explicitly selected by the caller is added. The stage is a
COPY of the original town map. No input picture is passed to this function.
"""
from pathlib import Path
from PIL import Image, ImageDraw
from engine.director_adapter import DrawingPlan, Instruction, validate_plan

def overlay_plan(town_image_path, plan:DrawingPlan, destination, *, anchor=(1200,1800), scale=0.55):
    validate_plan(plan)
    with Image.open(town_image_path) as inp: out=inp.convert('RGB').copy()
    ink=ImageDraw.Draw(out)
    palette={'green':'#6ce5ab','cyan':'#30bdcb','yellow':'#f3d765','orange':'#eaa567','warm':'#f08eb3'}
    # Town coords (not renderer coords). Source artwork is never loaded here.
    for step in plan.instructions:
        if step.operation!='stroke':continue
        pts=[(round(anchor[0]+(x-360)*scale),round(anchor[1]+(y-240)*scale)) for x,y in step.coordinates]
        ink.line(pts,fill=palette[step.color],width=4,joint='curve')
    p=Path(destination);p.parent.mkdir(parents=True,exist_ok=True);out.save(p)
    return p
