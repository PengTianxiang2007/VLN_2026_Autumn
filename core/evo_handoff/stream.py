"""Per-session state operations. No edits to the resident neural network or its class."""
from copy import copy
from core.evo_recovery.experts import StreamSession


def sample_before(end):
    """Eight ordered frames strictly before an intervention or handback."""
    if end<=0:raise ValueError('History requires a previous observation')
    return [i*end//8 for i in range(8)]


class Pausable(StreamSession):
    """Keep an explicit handle on the *session's own* unexecuted action queue."""
    def __init__(self,factory,instruction):
        super().__init__(factory,instruction)
        self.policy=copy(self.policy)
        parse=self.policy.parse_actions
        state={}
        def capture(text):
            state['queue']=parse(text)
            return state['queue']
        self.policy.parse_actions=capture
        self.state=state
        self.timeline=[]
        self.boundary_trim=0

    def _plan(self,step,frames,actions,raw):
        # A forced refresh can change the phase of the four-action blocks. The
        # native generator supplies visual memory only ON its 32-step boundary.
        if self.state.get('realign'):
            period=self.policy.num_frames
            capacity=period-step%period
            if len(actions)>capacity:
                self.boundary_trim+=len(actions)-capacity
                del self.state['queue'][capacity:]
                actions=actions[:capacity]
        super()._plan(step,frames,actions,raw)

    def propose(self,obs,frame):
        self.timeline.append(frame)
        r=super().propose(obs,frame)
        if self.state['queue']!=self.pending:
            raise RuntimeError('Native action queue mismatch')
        r['frames']=[self.timeline[i-self.origin] for i in r['frames']]
        return r

    def discard(self):
        """The first proposed action is already yielded. Invalidate the rest of this block."""
        assert self.native is not None and self.pending==self.state['queue']
        self.state['queue'].clear()
        self.pending.clear()
        self.state['realign']=True


class _FirstBundle:
    """Use the native visual memory encoder for exactly the first new conversation."""
    def __init__(self,model,images,frame):
        self._model=model
        self._images=images
        self._frame=frame

    def __getattr__(self,name):
        return getattr(self._model,name)

    def generate(self,**kw):
        if self._images is not None:
            import torch
            from utils.utils import MEMORY_TOKEN_INDEX
            x=kw['images']
            assert x.shape[:2]==(1,1) and kw['time_ids'][0][0]==0
            assert int((kw['inputs']==MEMORY_TOKEN_INDEX).sum())==1
            assert self._model.model.num_history==len(self._images)==8
            history=torch.stack(self._images).unsqueeze(0).to(device=x.device,dtype=x.dtype)
            kw.update(images=torch.cat((history,x),dim=1),time_ids=[[self._frame]],
                      depths=None,poses=None,intrinsics=None)
            self._images=None
        return self._model.generate(**kw)


class WithHistory(StreamSession):
    """Bootstrap a new conversation with eight real earlier RGB observations, then use native blocks."""
    def __init__(self,factory,instruction,frame,history):
        from utils.utils import DEFAULT_MEMORY_TOKEN
        assert len(history)==8 and frame>0
        ids=[i for i,_ in history]
        assert ids==sorted(ids) and 0<=ids[0] and ids[-1]<frame
        prep=factory.policy.image_processor.preprocess
        obs=[prep(images=im,return_tensors='pt')['pixel_values'][0] for _,im in history]
        super().__init__(factory,instruction)
        self.policy=copy(self.policy)
        self.policy.model=_FirstBundle(self.policy.model,obs,frame)
        template=self.policy.preprocess_qwen
        first=[True]
        def prompt(sources,*args,**kwargs):
            if first[0]:
                assert kwargs.get('add_system') and DEFAULT_MEMORY_TOKEN not in sources[0][0]['value']
                sources[0][0]['value']+=f' These are your historical observations {DEFAULT_MEMORY_TOKEN}.'
                first[0]=False
            return template(sources,*args,**kwargs)
        self.policy.preprocess_qwen=prompt
        self.history_ids=ids
        self.h=frame

    def propose(self,obs,frame):
        if self.native is None:assert frame==self.h
        r=super().propose(obs,frame)
        if self.frames==[self.h]:r['frames']=self.history_ids+r['frames']
        return r
