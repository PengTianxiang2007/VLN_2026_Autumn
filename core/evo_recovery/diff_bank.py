"""No-flow memory for M13-diff. Frozen RouteMemory stays reproducible."""
import cv2
from .navigation_bank import NavigationBank
from .spatial import RouteMemory


def frame_difference(previous, current, action):
    """A changed image corroborates an action, without measuring displacement."""
    delta = cv2.norm(previous, current, cv2.NORM_L1) / previous.size
    if delta <= 1.0:
        return "static"
    return "advanced" if action == 1 else "rotation"


class DifferenceTimeline(RouteMemory):
    """Override the frame writer only. All other spatial rules remain frozen."""
    def push(self,t,action,gray,feature=None,boundary=False):
        if self.closed or t!=len(self.frames) or t>self.budget or (action is None)!=(t==0):
            raise ValueError('noncausal or closed stream')
        if t and action not in (1,2,3):raise ValueError('STOP is a proposal, not an action')
        kind=frame_difference(self.last_gray,gray,action) if t else 'start'
        self.last_gray=gray
        if kind=='advanced':self.advanced+=1
        record=dict(frame=t,actor='expert' if t else 'start',executed=('stop','forward','left','right')[action] if t else None,
                    observation_ref=t,pose_source='rgb_only',motion=kind,budget=self.budget-t)
        self.frames.append(record)
        self.pending_path.append(record)
        if action in (2,3):
            side=record['executed']
            if self.turns and self.turns[-1]['end']==t-1 and self.turns[-1]['side']==side:
                self.turns[-1]['end']=t
                self.turns[-1]['observed']|=kind=='rotation'
            else:
                self.turns.append(dict(start=t-1,end=t,side=side,observed=kind=='rotation'))
                self.pending_turn.append(self.turns[-1])
        if feature is not None:
            reason='start' if not t else 'window' if boundary else 'turn' if action in (2,3) else 'approach'
            self._arrive(t,gray,feature,kind,reason)


class DifferenceBank(NavigationBank, DifferenceTimeline):
    """NavigationBank.push delegates the per-frame update to DifferenceTimeline."""

    def snapshot(self):
        return dict(super().snapshot(), motion_source="gray_mean_abs_diff_gt_1")
