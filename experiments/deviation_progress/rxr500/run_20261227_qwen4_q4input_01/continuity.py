"""Two general input variants. Preserve the candidate D code and the native bank writer."""
from unittest.mock import patch
import json
import inputs_only as original
from inputs_only import TextCase,VERSIONS,DISTANCE,PATH
from experiment import replay

CONTINUITY='The previous assessment is tentative. Check whether the motion in these images continues or corrects the preceding path. Judge the current route from the evidence, even if it contradicts that assessment.'
IDENTITY='Identify the requested place by the sequence of actual transitions, not by one matching view. Check the fallible notes against the images.'
VERSIONS.update(G=dict(segment=CONTINUITY,stage=PATH,approach=DISTANCE),
                H=dict(segment=CONTINUITY,stage=IDENTITY,approach=DISTANCE))

class ContinuityCase(TextCase):
    def advance(self):
        project=original.selected
        def read(memory):
            notes=project(memory)
            recent=memory['temporal'][-1]
            self.previous=dict(end=recent['end'],assessment=recent['verdict'])
            if self.variant=='H':
                notes['recent_observations']=[dict(frame=r['evidence'],fact=r['fact'])
                    for r in memory['temporal'] if r['fact'] and r['evidence'] is not None][-4:]
                # Show order with frame citations. Do not substitute the unobserved remainder.
                p=memory['progress']
                notes.pop('last_supported_goal',None)
                notes['supported_prefix']=[dict(frame=f,goal=g) for g,f in zip(p['goals'],p['proof'])]
            return notes
        with patch.object(original,'selected',read):
            return super().advance()
    def request(self):
        if self.pending['kind']!='segment':return super().request()
        messages,schema=replay.Case.request(self)
        # The original prior already contains the last fact, fork and progress proof.
        suffix='Previous assessment: '+json.dumps(self.previous)
        messages[0]['content']=CONTINUITY+'\n'+messages[0]['content']
        messages[1]['content'][0]['text']+='\n'+suffix
        self.addition=dict(system=messages[0]['content'],user_suffix=suffix)
        return messages,schema
