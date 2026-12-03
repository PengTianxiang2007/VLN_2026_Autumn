"""Causal action gate for the native StreamVLN RxR evaluator."""
import json
from pathlib import Path

from core.codex_client import now, save, sha256
from core.codex_serial_runtime import ReviewWorker
from scripts.run_rxr_recovery import ARCH, current_pose, drive_live


class LiveEpisode:
    def __init__(self, env, capture, episode, output):
        self.env = env
        self.capture = capture
        self.folder = capture.directory.resolve()
        self.output = Path(output)
        self.eid = str(episode.episode_id)
        self.recovery_actions = 0
        self.worker = None
        self.config = json.loads((self.output/'config.json').read_bytes())
        save(self.folder/'config.json', self.config)
        save(self.folder/'start.json',dict(episode_id=self.eid,scene=Path(episode.scene_id).stem,
             instruction=episode.instruction.instruction_text,start_utc=now()))
        self.status('native_navigation',0)

    def status(self,phase,frame):
        save(self.output/'live.json',dict(episode_id=self.eid,phase=phase,frame=frame,utc=now(),
                                         attempt=str(self.folder)))

    def __enter__(self):
        self.worker=ReviewWorker(self.folder,python=ARCH/'.runtime/crossing_vllm27/bin/python')
        return self

    def __exit__(self,typ,value,trace):
        if self.worker is not None:
            self.worker.close()
        if typ is not None:
            self.status('technical_error',None)

    def boundary(self,frame,action,obs,positions):
        path=self.folder/f'{frame:04d}.png'
        terminal = action in (None,0)
        self.status('terminal_review' if terminal else 'live_review',frame)
        row=self.worker.request(dict(episode_id=self.eid,frame=frame,stop_requested=terminal,
                 native_front=dict(image=path.name,sha256=sha256(path))),lambda:None)
        decision=row['decision']
        if decision=='continue' and not terminal:
            return False
        if decision=='stop' and terminal:
            self.status('backbone_horizon' if action is None else 'native_stop',frame)
            return action is None
        if decision!='deviated':
            raise RuntimeError(f'Unexpected live decision {decision} at {frame}')
        self.worker.close()
        self.worker=None
        self.status('live_codex_recovery',frame)
        dest=self.folder/'recovery'
        dest.mkdir()
        case=dict(episode_id=self.eid,alarm_available_frame=frame,parent=row['thread_id'],
                  rollback_target=row['rollback_target'],model=self.config['model'],
                  effort=self.config['reasoning_effort'],original=None)
        save(dest/'handoff.json',dict(**case,pose=current_pose(self.env),review_turn=row['review_turn'],
                                      native_rgb_sha256=sha256(path),utc=now()))
        def after_step(action_id,observation):
            self.recovery_actions+=1
            self.capture.frame(frame+self.recovery_actions,action_id,observation,self.env)
            xyz=self.env.sim.get_agent_state().position.tolist()
            if xyz!=positions[-1]:
                positions.append(xyz)
        drive_live(self.env,case,dest,obs['rgb'][:,:,:3],after_step=after_step)
        self.status('recovery_complete',frame+self.recovery_actions)
        return True
