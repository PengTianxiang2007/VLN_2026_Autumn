"""The only new policy branch is review -> physical execution on repeated deviation."""
from copy import deepcopy
from prepare import save
import routes
from core.evo_recovery.codex_branch import CodexFailure
from scripts.v3b_api_pool import ApiEpisode

class Episode(ApiEpisode):
    def run(self):
        self.version=self.version.replace('codex_v3b_pool_', 'api_v3b_repeat_',1)
        return super().run()

def direct_tools(tools):
    # No choose_recovery. Preserve the historical anchor check in the existing handoff.
    tools=[deepcopy(t) for t in tools if t['function']['name']!='choose_recovery']
    handoff=next(t['function'] for t in tools if t['function']['name']=='handoff')
    handoff['description']=('Hand back to a fresh expert at the current frame. Confirm alignment and '
        'visual return to the missed junction. fork_frame is the historical frame you inspected '
        'as the return anchor. recovery is a short bridge if needed. resume_goal is the first '
        'unfinished original goal after the bridge. Use adapted_goal="" to reuse its exact '
        'wording. Later goals are appended automatically.')
    fields=handoff['parameters']
    fields['properties']['fork_frame']={'type':'integer','minimum':0}
    fields['required'].append('fork_frame')
    return tools

class DirectControl:
    """Keep the same live motion, visual feedback, and physical handback validation."""
    def __init__(self,loop,number):
        self.loop=loop
        self.trace=loop.trace
        loop.choice=dict(mode='takeover',reason='repeat_deviation',frame=loop.trace.frame,
                         confirmed_deviations=number,fork_frame=-1)

    def dispatch(self,name,args):
        loop=self.loop
        if name=='choose_recovery':raise ValueError('Physical takeover is already active.')
        if name!='handoff':return loop.dispatch(name,args)
        fields=dict(args)
        anchor=fields.pop('fork_frame',None)
        if type(anchor)!=int or not 0<=anchor<=loop.review.frame or anchor not in loop.seen:
            raise ValueError('Inspect the historical view of the missed junction and report its frame in fork_frame.')
        result=loop.dispatch(name,fields)
        loop.choice['fork_frame']=anchor
        return result

class Agent(routes.Agent):
    # The standard driver creates one agent per episode attempt. A handback replaces
    # only the native expert session, never this counter.
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.confirmed=0

    def review(self,review,trace):
        verdict=super().review(review,trace)
        if verdict=='deviation':self.confirmed+=1
        direct=verdict=='deviation' and self.confirmed>=2
        save(trace.root/f'alarm-{self.count:03d}'/'routing.json',
             dict(verdict=verdict,confirmed_deviations=self.confirmed,direct=direct,
                  stages=['review'] if verdict=='false_alarm' else
                         ['review','execute'] if direct else ['review','select','execute']))
        return verdict

    def recover(self,loop,folder):
        if loop.verdict!='deviation' or self.confirmed<2:
            return super().recover(loop,folder)
        if not self.thread:raise CodexFailure('missing_review_thread')
        folder.mkdir()
        loop.seen.update(loop.review.seen)
        direct=DirectControl(loop,self.confirmed)
        original=self.api.tools
        try:
            self.api.tools=direct_tools(original)
            self._stage(direct,folder,'execute',self.prompts['direct'],
                        dict(review_verdict=loop.verdict,confirmed_deviations=self.confirmed,
                             current_frame=loop.trace.frame,moves_left=loop.remaining),
                        explicit_views=True)
        finally:
            self.api.tools=original
        if loop.result is None:raise CodexFailure('missing_handoff')
        self.handbacks.append(dict(pause_frame=loop.review.frame,handoff_frame=loop.trace.frame,
                                   mode='takeover',instruction=loop.result['instruction']))
        self.close()
