"""Number 4: finite Sheet Engine observations -> explicit Doodle Director instructions.

This is a *chosen reading*, not a universal semantic inference. The private
source image is never given to this adapter or to the renderer. A caller
selects a reader and a candidate state. Only the resulting value enters.

The adapter creates a fresh independently drawable sheet, not a tracing.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Mapping
import hashlib, json, math


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)


def _vector(value: Any) -> list[float]:
    """Coerce finite reader observations into bounded drawing parameters.

    String tokens are digests, not imported glyphs or source pixels.
    Numeric values are bounded; structure changes can alter parameters.
    """
    output=[]
    def walk(v):
        if isinstance(v, bool):output.append(float(v))
        elif isinstance(v,(float,int)):
            if not math.isfinite(v):raise ValueError('nonfinite observation')
            output.append(math.tanh(float(v)/8))
        elif isinstance(v,(list,tuple)):
            for x in v:walk(x)
        elif isinstance(v,str):
            digest=hashlib.sha256(v.encode('utf-8')).digest()
            output.extend(((digest[i]/255)*2-1) for i in range(3))
        elif v is None:output.append(0.0)
        else:raise TypeError(f'unsupported observation value {type(v).__name__}')
    walk(value)
    if not output:raise ValueError('empty reader observation')
    return output[:64]


@dataclass(frozen=True)
class Instruction:
    operation: str
    group: str
    coordinates: tuple[tuple[float, float], ...] = ()
    color: str = 'green'
    layer: str = 'ink'
    frames: int = 0
    milliseconds: int = 0
    caption: str = ''


@dataclass(frozen=True)
class DrawingPlan:
    schema: str
    reader_id: str
    state_id: str
    observation_digest: str
    interpretation_id: str
    instructions: tuple[Instruction, ...]
    glyph_mark_id: str|None = None

    def document(self):
        return asdict(self)


def plan_observation(reader_id: str, state_id: str, value: Any, *, interpretation_id: str,
                     accepted_mark: Mapping[str,Any]|None = None) -> DrawingPlan:
    """Plan a new sheet using ONLY a reader's measured value.

    Interpretation is explicitly selected by the caller. A mismatch mark
    may appear only if an explicit prior `continue_with_mark` is submitted.
    It is labeled unresolved; no guessed bridge or solution is drawn.
    """
    if not all(isinstance(x,str) and x.strip() for x in (reader_id,state_id,interpretation_id)):
        raise ValueError('reader, state and interpretation must be named')
    nums=_vector(value)
    digest=hashlib.sha256(canonical(value).encode()).hexdigest()
    # Distinct reader ids and observations determine independent ink paths,
    # but this does NOT imply a unique interpretation of the source sheet.
    token=hashlib.sha256((reader_id+'|'+interpretation_id+'|'+digest).encode()).digest()
    count=3+token[0]%4
    paths=[]
    for j in range(count):
        center_x=110+(j%3)*230
        center_y=155+(j//3)*154
        n=nums[j%len(nums)]
        curvature=0.5+abs(nums[(j+1)%len(nums)])
        radius=22+45*abs(n)+token[1+j]%15
        phase=(token[8+j]/255)*math.tau
        pts=[]
        for k in range(45):
            t=2*math.pi*k/44
            twist=math.sin(t*(1+j%3)+phase)*curvature*12
            x=center_x+(radius+twist)*math.cos(t+phase/4)
            y=center_y+(radius*0.68+twist)*math.sin(t)
            pts.append((round(x,2),round(y,2)))
        paths.append(Instruction('stroke',f'ink_{j}',tuple(pts),
                                 ('green','cyan','yellow','orange')[j%4]))
    steps=[]
    for p in paths:
        steps.append(p)
        steps.append(Instruction('draw',p.group,frames=7,milliseconds=110,caption='Reader: '+reader_id[:42]))
    mark_id=None
    if accepted_mark is not None:
        if not isinstance(accepted_mark,Mapping) or not accepted_mark.get('mark_id') or accepted_mark.get('status')!='unresolved':
            raise ValueError('only an explicit unresolved glyph mark is accepted')
        mark_id=str(accepted_mark['mark_id'])
        # New ink, never an inferred reconciliation of two conflicting readings.
        points=tuple((350+18*math.cos(k*math.tau/22),365+18*math.sin(k*math.tau/22)) for k in range(23))
        steps.append(Instruction('stroke','unresolved_mark',points,'warm'))
        steps.append(Instruction('draw','unresolved_mark',frames=8,milliseconds=110,caption='Unresolved new mark.'))
    steps.append(Instruction('hold','',milliseconds=850,caption='A new sheet, not a copied image.'))
    return DrawingPlan('pawne.sheet-director-plan.v1',reader_id,state_id,digest,
                       interpretation_id,tuple(steps),mark_id)


def plan_from_observations(observations: Mapping[str,Mapping[str,Any]],
                           reader_id:str,state_id:str,interpretation_id:str,*,accepted_mark=None):
    """Number 2 `observe` output -> drawing plan, no image bytes passed."""
    return plan_observation(reader_id,state_id,observations[reader_id][state_id],
                            interpretation_id=interpretation_id,accepted_mark=accepted_mark)


def validate_plan(plan: DrawingPlan):
    if plan.schema!='pawne.sheet-director-plan.v1':raise ValueError('unsupported plan schema')
    names=set()
    for i in plan.instructions:
        if i.operation=='stroke':
            if i.group in names:raise ValueError('duplicate ink group')
            names.add(i.group)
            if i.layer!='ink' or len(i.coordinates)<2:raise ValueError('invalid ink stroke')
            if any(not (3<=x<=717 and 78<=y<=438) for x,y in i.coordinates):
                raise ValueError('stroke outside sheet drawing area')
        elif i.operation=='draw':
            if i.group not in names or not 1<=i.frames<=200:raise ValueError('missing ink group or invalid frames')
        elif i.operation=='hold':
            if not 10<=i.milliseconds<=100000:raise ValueError('invalid hold')
        else:raise ValueError('unknown drawing instruction')
    return True


def render_plan(plan: DrawingPlan, output_path: str|Path, *, director_module=None) -> dict:
    """Use ORIGINAL Director/Stroke implementations, never image paste API."""
    validate_plan(plan)
    if director_module is None:
        import importlib.util,sys
        vendor=Path(__file__).resolve().parents[1]/'vendor'/'doodle_director_original.py'
        spec=importlib.util.spec_from_file_location('pawne_doodle_director_original',vendor)
        module=importlib.util.module_from_spec(spec)
        sys.modules[spec.name]=module
        spec.loader.exec_module(module)
        director_module=module
    dd=director_module
    director=dd.Director('A sheet has readers',subtitle='Independent interpretation',seed=918,ms=110)
    palettes={'green':dd.INK,'cyan':dd.CYAN,'yellow':dd.YELLOW,'orange':dd.ORANGE,'warm':dd.WARM}
    for step in plan.instructions:
        if step.operation=='stroke':
            director.group(step.group,[dd.Stroke(step.group,list(step.coordinates),
                              palettes[step.color],2.5,scene_seed=918)],layer='ink')
        elif step.operation=='draw':
            director.draw(step.group,frames=step.frames,ms=step.milliseconds,caption=step.caption)
        elif step.operation=='hold':director.hold(step.milliseconds,step.caption)
    output_path=Path(output_path)
    output_path.parent.mkdir(parents=True,exist_ok=True)
    frames,total,problems=director.save(str(output_path))
    report={'frames':frames,'duration_ms':total,'layout_problems':problems,
            'plan_sha256':hashlib.sha256(canonical(plan.document()).encode()).hexdigest(),
            'render_path':output_path.name,'uses_private_source_pixels':False,
            'glyph_mark_id':plan.glyph_mark_id}
    return report


def save_plan(plan:DrawingPlan,path:str|Path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(plan.document(),indent=2,ensure_ascii=True)+'\n')
