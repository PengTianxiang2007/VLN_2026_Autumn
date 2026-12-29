"""CPU-only post hoc geometry. Never import from an online supervisor or evaluation worker."""
import json
import math
import re
from pathlib import Path


class Walker:
    def __init__(self,root):
        self.navs={}
        self.assets=root/'backbone/streamvln/data/scene_datasets'

    def create(self,task):
        import habitat_sim as hs
        import numpy as np
        from habitat_sim.utils.common import quat_from_coeffs
        scene=task['scene_id']
        if scene not in self.navs:
            pf=hs.PathFinder()
            assert pf.load_nav_mesh(str(self.assets/Path(scene).with_suffix('.navmesh')))
            self.navs[scene]=pf
        self.nav=self.navs[scene]
        self.task=task
        self.goal=np.asarray(task['goals'][0]['position'],dtype=np.float32)
        self.graph=hs.scene.SceneGraph()
        config=hs.agent.AgentConfiguration()
        for name,x in zip(('move_forward','turn_left','turn_right'),(.25,15.,15.)):
            config.action_space[name].actuation.amount=x
        self.robot=hs.Agent(self.graph.get_root_node().create_child(),config)
        self.robot.controls.move_filter_fn=self.nav.try_step
        state=hs.AgentState()
        state.position=np.asarray(task['start_position'],dtype=np.float32)
        state.rotation=quat_from_coeffs(np.asarray(task['start_rotation']))
        self.robot.set_state(state)

    def geodesic(self,p):
        import habitat_sim as hs
        path=hs.ShortestPath()
        path.requested_start=p
        path.requested_end=self.goal
        assert self.nav.find_path(path)
        return float(path.geodesic_distance)

    def trace(self,task,s):
        self.create(task)
        assert 'S' not in s[:-1] and 0<len(s)<=500
        try:
            loc=[self.robot.get_state().position.copy()]
            for a in s:
                if a!='S':
                    self.robot.act(dict(F='move_forward',L='turn_left',R='turn_right')[a])
                loc.append(self.robot.get_state().position.copy())
            return loc
        finally:self.robot.close()

    def replay(self,task,actions,result):
        xyz=self.trace(task,actions)
        d=self.geodesic(xyz[-1])
        length=sum(math.dist(a,b) for a,b in zip(xyz,xyz[1:]))
        initial=self.geodesic(xyz[0])
        success=int(actions[-1]=='S' and d<3.)
        efficiency=initial/max(initial,length)*success
        assert result['success']==success and abs(efficiency-result['spl'])<.001, (
            task['episode_id'],success,d,efficiency,result['success'],result['spl'])
        return xyz


def literal_tail(original,command,spans):
    """Preservation of original words; paraphrases can keep semantics without a positive score."""
    norm=lambda text:' '+' '.join(re.findall(r'\w+',text.lower()))+' '
    tail=norm(original[spans[-1]['lo']:])
    cmd=norm(command)
    return int(tail in cmd),int(cmd.count(tail)>1)
