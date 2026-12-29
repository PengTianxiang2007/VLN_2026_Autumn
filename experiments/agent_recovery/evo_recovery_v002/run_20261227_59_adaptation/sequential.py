"""A single observed result per correction. No access to episodes or geography."""
from collections import Counter
from copy import deepcopy
from core.evo_turnback.choice import empty, sector, update, prefer, COLD, WARM

METHODS=('frozen','greedy','fixed_probe','accumulate','once','refresh','scratch')


def opposite(arm):
    return COLD if arm==WARM else WARM


def losses_to_switch(cell):
    """Minimum further observations needed to change a greedy decision with no exploration."""
    (c,n),(h,m)=cell[COLD],cell[WARM]
    if min(n,m)<2:raise ValueError('Need both inputs represented')
    margin=(h+1)*(n+2)-(c+1)*(m+2)
    if margin>0:
        return (margin+c)//(c+1)     # Ties go to cold
    return (-margin)//(h+1)+1


class Learner:
    def __init__(self, release, method):
        if method not in METHODS:raise ValueError(method)
        self.method=method
        self.current={z:COLD if method=='scratch' else prefer(v) for z,v in release.items()}
        self.counts=deepcopy(release) if method in ('greedy','accumulate') else empty()
        self.seen=Counter()
        self.locked=set()

    def choose(self,correction):
        z,angle=sector(correction)
        self.seen[z]+=1
        i=self.seen[z]
        explore=self.method not in ('frozen','greedy') and (i in (2,4) or (i>4 and (i-4)%3==0))
        action=opposite(self.current[z]) if explore else self.current[z]
        return dict(sector=z,angle=angle,preferred=self.current[z],rank=i,probe=int(explore),chosen=action)

    def end_batch(self,feedback):
        if self.method in ('frozen','fixed_probe'):return
        update(self.counts,feedback)
        for z,cell in self.counts.items():
            if z in self.locked or min(v[1] for v in cell.values())<2:continue
            self.current[z]=prefer(cell)
            if self.method=='once':self.locked.add(z)
