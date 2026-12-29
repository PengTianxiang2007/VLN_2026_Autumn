"""A causal local signal. Never interprets a new direction or a stop as success."""
import math


class Revisit:
    def __init__(self):
        self.x=self.z=self.yaw=0
        self.handoff=None
        self.n=0
        self.first=None
        self.displacement=0.

    def step(self,move):
        if self.handoff is not None and self.n>=32:return
        if move=='L':self.yaw=(self.yaw+1)%24
        elif move=='R':self.yaw=(self.yaw-1)%24
        elif move=='F':
            self.x+=.25*math.sin(self.yaw*math.pi/12.)
            self.z+=.25*math.cos(self.yaw*math.pi/12.)
        elif move!='S':raise ValueError('Unknown action')
        if self.handoff is None:return
        self.n+=1
        self.displacement=max(self.displacement,math.dist((self.x,self.z),self.handoff))
        if self.first is None and math.hypot(self.x,self.z)<=1.+1e-9:self.first=self.n

    def hand_over(self):
        assert self.handoff is None
        self.handoff=(self.x,self.z)

    def label(self):
        assert self.handoff is not None
        if math.hypot(*self.handoff)<1.5-1e-9:return 'unknown'
        if self.first is not None:return 'revisit'
        if self.n==32 and self.displacement>=1.-1e-9:return 'away'
        return 'unknown'


def observed(back,following):
    r=Revisit()
    for a in back:r.step(a)
    r.hand_over()
    for a in following[:32]:r.step(a)
    return r
