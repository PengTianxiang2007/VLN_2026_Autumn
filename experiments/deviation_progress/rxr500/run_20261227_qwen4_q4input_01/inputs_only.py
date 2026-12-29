"""Adapt only the text seen by the detector. Do not modify the memory object or verdicts."""
from unittest.mock import patch
import json
import replay
from core.evo_recovery import route_review_interval as interval

NOTES='Earlier notes are fallible. Check them against the images to identify the intended stopping area.'
POSITION='Judge position, not facing direction. Trace the target through recent turns and judge distance to the nearest acceptable stopping point.'
ROUTE='Check the route in order against the views. A turn changes what is visible without proving that a different path was taken.'
PATH='Match the route in sequence. A similar final landmark alone cannot establish arrival. Use prior observations as clues and check them against the views.'
MOTION='Track the path across the recent observations. Judge whether the robot is still on the instructed path. A change in view alone is weak evidence of taking a wrong branch, and one locally plausible step need not resolve a wrong turn.'
DISTANCE="""Estimate the remaining walk to the instructed stopping area using these ordered front views, recent actions and fallible earlier observations. F moves at most 0.25 m. L and R rotate 15 degrees in place.
Identify the intended location from the approach. A landmark beside or just behind the camera may be within reach even when out of view. Look for intervening walkable space or a required crossing to establish a shortfall.
Return JSON. goal is the last requirement quoted verbatim, cue is one visible fact, and assessment is nearby within about 3 m of the stopping area, substantial if clearly farther, incompatible for a visibly different approach or place, or uncertain if the images do not resolve it."""
VERSIONS={
    'A':{'approach':NOTES},
    'B':{'approach':NOTES+' '+POSITION},
    'C':{'stage':NOTES+' '+ROUTE,'approach':NOTES+' '+POSITION},
    'D':{'stage':PATH,'approach':DISTANCE},
    'E':{'segment':MOTION,'approach':DISTANCE},
    'F':{'segment':MOTION,'stage':PATH,'approach':DISTANCE},
}
def selected(memory):
    """A read-only projection of previously committed records, before the new observation."""
    p=memory['progress']
    notes=[dict(frame=row['evidence'],fact=row['fact']) for row in memory['temporal']
           if row['fact'] and row['evidence'] is not None][-2:]
    out={'recent_observations':notes}
    if p['proof']:
        i=len(p['proof'])-1
        out['last_supported_goal']={'text':p['goals'][i],'frame':p['proof'][i]}
    fork=next((f for f in reversed(memory['spatial']) if f['choice']),None)
    if fork:
        out['last_taken_exit']={'frame':fork['via'],'exit':fork['exits'][fork['choice']-1]}
    return out

class TextCase(replay.Case):
    @property
    def variant(self):return self.folder.parent.name
    def advance(self):
        self.notes=None
        finish=interval.finish
        def before_stop(memory,*args,**kwargs):
            self.notes=selected(memory)
            return finish(memory,*args,**kwargs)
        original=interval.input_for
        def with_notes(version):
            prepare=original(version)
            def read(memory,*args,**kwargs):
                if 'segment' in VERSIONS[self.variant]:
                    self.notes=selected(memory)
                return prepare(memory,*args,**kwargs)
            return read
        # No memory is mutated by these hooks. They execute only in the serial state machine.
        with patch.object(interval,'finish',before_stop),patch.object(interval,'input_for',with_notes):
            return super().advance()
    def request(self):
        messages,schema=super().request()
        kind=self.pending['kind']
        extra=VERSIONS[self.variant].get(kind)
        self.addition=None
        if extra:
            assert self.notes is not None and kind in ('stage','approach','segment')
            # Save the added plain text for exact reproduction, not in the memory.
            note='Earlier notes: '+json.dumps(self.notes,ensure_ascii=False)
            if kind=='segment':
                # The unmodified segment input already contains the current proof and latest fork.
                note='Recent observations: '+json.dumps(self.notes['recent_observations'],ensure_ascii=False)
            messages[0]['content']=extra if extra==DISTANCE else extra+'\n'+messages[0]['content']
            messages[1]['content'][0]['text']+='\n'+note
            self.addition=dict(system=messages[0]['content'],user_suffix=note)
        return messages,schema
    def commit(self,answer,info):
        super().commit(answer,dict(info,profile=self.variant,added_text=self.addition))
