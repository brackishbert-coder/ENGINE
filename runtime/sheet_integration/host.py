"""Optional, passive Sheet Engine coupling at actual Pawn-E meetings.

A meeting creates a plan *proposal* from a named observation. It does not
install a new town object or execute a machine selection by itself.
All source images are outside the live simulator and drawing renderer.
"""
from __future__ import annotations
from pathlib import Path
import json, os
from integration.host import LivePawnE
from engine.director_adapter import plan_observation, save_plan

class SheetLivePawnE(LivePawnE):
    def __init__(self, *, choices=None, callbacks=None, observations=None, selections=None):
        super().__init__(choices=choices, callbacks=callbacks)
        if observations is None and os.environ.get('PAWNE_SHEET_OBSERVATIONS'):
            observations=json.loads(Path(os.environ['PAWNE_SHEET_OBSERVATIONS']).read_text())
        if selections is None and os.environ.get('PAWNE_SHEET_SELECTIONS'):
            selections=json.loads(Path(os.environ['PAWNE_SHEET_SELECTIONS']).read_text())
        self.sheet_observations=observations or {}
        self.sheet_selections=selections or {}
        self.sheet_plans=[]
        self.sheet_status='attached'

    def encounter(self, *, conversation_index, time, pair, location, midpoint):
        record=super().encounter(conversation_index=conversation_index,time=time,pair=pair,
                                 location=location,midpoint=midpoint)
        selection=self.sheet_selections.get(str(conversation_index))
        if selection is None:
            record['sheet']='no interpretation selected'
            return record
        reader=selection['reader_id'];state=selection['state_id'];author=selection['interpretation_id']
        # No fallback/guessing of missing reader or state.
        val=self.sheet_observations[reader][state]
        plan=plan_observation(reader,state,val,interpretation_id=author)
        proposal={'conversation_index':conversation_index,'offer_id':record['offer_id'],
                  'reader_id':reader,'state_id':state,'interpretation_id':author,
                  'observation_digest':plan.observation_digest,
                  'plan':plan.document(),'status':'proposed_not_executed'}
        self.sheet_plans.append(proposal)
        record['sheet']='plan proposed; not executed'
        return record

    def export(self):
        data=super().export()
        data['sheet_engine']={'format':'pawne.sheet-live.v1',
            'plans':self.sheet_plans,'status':self.sheet_status,
            'source_images_in_renderer':False,'default_choice':None}
        return data

    def detach_sheet(self):
        self.sheet_status='detached'
        self.sheet_selections={}
        return self
