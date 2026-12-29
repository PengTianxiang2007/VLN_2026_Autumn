"""Eight independent from-start evaluations of all OpenNav100 episodes."""
from contextlib import ExitStack
from pathlib import Path
import fcntl
import gzip
import importlib.util
import json
import shutil
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
PREVIOUS=HERE.parent/"run_20261211_sol_low_rsi10_01"
sys.path.insert(0,str(PREVIOUS))
import queued as queue
import rounds
from run import ONLINE, RT, BASE, initial_bank, alarm_checkpoints, read, save, now
from core import rxr_handoff as handoff

OUT=ROOT/"outputs"/HERE.relative_to(ROOT/"experiments")
queue.OUT=rounds.OUT=OUT
rounds.COHORT=100
ROUNDS=8
DATA=BASE/"resources/assets/StreamVLN/opennav100"
CONFIG=ONLINE/"vln_r2r.yaml"


def prepare(*, paired_results=None):
    annotations=json.load(gzip.open(DATA/"rand100.json.gz","rt"))["episodes"]
    published=read(DATA/"episodes.json")["episodes"]
    original={}
    for lane in range(2):
        source=ONLINE/f"lane{lane}"
        for line in (source/"result.json").read_text().splitlines():
            r=json.loads(line)
            original[str(r["episode_id"])]=dict(success=r["success"],spl=r["spl"])
        dest=OUT/f"supervisor{lane}"
        dest.mkdir(exist_ok=True)
        for name in ["config.json",*read(source/"config.json")["prompts"].values()]:
            shutil.copyfile(source/name,dest/name)
        if not (dest/"source").exists():
            (dest/"source").symlink_to(RT/"source")
    episodes={str(e["episode_id"]):e for e in annotations}
    ids=[str(e["episode_id"]) for e in published]
    assert len(ids)==100 and set(ids)==set(original)==set(episodes) and len(set(ids))==100
    if paired_results is not None:
        baseline = {}
        for raw in paired_results.read_text().splitlines():
            result = json.loads(raw)
            eid = str(result["episode_id"])
            if (eid in baseline or result["seed"] != 100 or
                    result["episode_instruction"] != episodes[eid]["instruction"]["instruction_text"]):
                raise ValueError(f"Incompatible baseline for {eid}")
            baseline[eid] = dict(success=result["success"], spl=result["spl"])
        if set(baseline) != set(ids):
            raise ValueError("Incomplete paired baseline")
        original = baseline
    rows=[dict(case="episode-"+eid,episode_id=eid,instruction=episodes[eid]["instruction"]["instruction_text"],
               baseline=original[eid],full_control=None) for eid in ids]
    save(OUT/"cohort.json",dict(cases=rows,rounds=ROUNDS,backbone=queue.BACKBONE,seed=100,initial_bank="W0",memory="notes,cases,skills",
                               initial_horizon=500,recovery_budget=300,max_interventions=3))
    initial_bank()
    return rows


def start_episode(task,row,cfg_lane):
    import habitat
    from core.rxr_qwen_supervision import QwenSupervision

    attempt=Path(task["attempt"])
    save(attempt/"stage.json",dict(task,phase="active",gpu=queue.GPU,at=now()))
    config=OUT/f"supervisor{cfg_lane}/config.json"
    asena = queue.BACKBONE == "asenavln"
    if asena:
        from backbone.asenavln.rsi import opennav_config
        from backbone.streamvln.streamvln.rxr_capture import EpisodeCapture
        cfg=opennav_config(CONFIG)
    else:
        from habitat_extensions import measures
        from habitat_baselines.config.default import get_config
        cfg=get_config(str(CONFIG))
        spec=importlib.util.spec_from_file_location("full_start_capture",ONLINE/"rxr_capture.py")
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        EpisodeCapture=module.EpisodeCapture
    with habitat.config.read_write(cfg):
        cfg.habitat.dataset.split="val_unseen"
        cfg.habitat.simulator.habitat_sim_v0.gpu_device_id=0
    ds=habitat.make_dataset(cfg.habitat.dataset.type,config=cfg.habitat.dataset)
    episode,=[ep for ep in ds.episodes if str(ep.episode_id)==row["episode_id"]]
    ds.episodes=[episode]
    ref=json.load(gzip.open(DATA/"rand100_gt.json.gz","rt"))[row["episode_id"]]["locations"]
    with habitat.Env(config=cfg,dataset=ds) as env:
        env.seed(100)
        env.current_episode=episode
        obs=env.reset()
        scene=Path(episode.scene_id).stem
        capture=EpisodeCapture(attempt,scene,episode,ref)
        start=time.time()
        policy=queue.POLICY
        native=handoff.native_segment(policy,env,obs,row["instruction"],100)
        step=0
        capture.frame(0,None,obs,env)
        monitor=QwenSupervision(capture.directory,config)
        try:
            with monitor:
                monitor.arrived(0)
                monitor.observed(0,False)
                while not env.episode_over:
                    action=next(native) if step==0 else native.send(obs)
                    monitor.before_action(step)
                    if monitor.alarm:
                        raise handoff.NewAlarm()
                    obs=env.step(action)
                    step+=1
                    monitor.arrived(step)
                    capture.frame(step,action,obs,env)
                    monitor.observed(step,bool(env.episode_over))
        except handoff.NewAlarm:
            pass
        finally:
            native.close()
        alarm=monitor.alarm
        if alarm:
            result_path=capture.directory/"qwen_supervision/result.json"
            if not result_path.exists():
                save(result_path,dict(first_alarm=alarm,retained=monitor.retained,interrupted_for_recovery=True))
        meta=env.get_metrics()
        success=float(meta["success"])
        spl=float(meta["spl"])
        distance=float(meta["distance_to_goal"])
    live=attempt/"live_input"
    live.mkdir()
    plan=dict(seed=100,arm="handoff",movement_budget=300,habitat_config=str(CONFIG),record_rgbd=not asena,
              backbone=queue.BACKBONE,
              handoff_frame=step if alarm else None,
              task=dict(case=row["case"],episode_id=row["episode_id"],scene=scene,capture=str(capture.directory),
                        baseline_success=row["baseline"]["success"],baseline_spl=row["baseline"]["spl"]))
    save(live/"plan.json",plan)
    save(attempt/"first_leg.json",dict(start=start,end=time.time(),steps=step,alarm=alarm,
                                      capture=str(capture.directory),started_from_episode_origin=True))
    if alarm:
        guidance=read(RT/"frozen-R500/checkpoings.json")["checkpoint_guidance"]
        ck=alarm_checkpoints(capture.directory,row["case"],row["episode_id"],alarm,guidance)
        ck["alarm"]["available_at"]=step
        save(live/"checkpoings.json",ck)
        (live/"prompt.txt").write_text(handoff.PROMPT.format(instruction=row["instruction"],frame=step,budget=300))
        new=dict(task,index=1,role="recovery",input_dir=str(live),ready=time.time())
        save(attempt/"stage.json",dict(new,phase="queued"))
        return new
    result=dict(case=row["case"],episode_id=row["episode_id"],seed=100,success=success,spl=spl,distance=distance,
                original=row["baseline"],moves=step,turns=0,interventions=[],total_agent_moves=0,
                recovery_s=0,attempt=attempt.name,stop_reason="native_episode_end",first_alarm=None)
    save(attempt/"native_result.json",result)
    save(attempt.parent/"score.json",result)
    return None


def execute(task,row,cfg_lane):
    if task["index"]==0:
        handoff.setup_supervision(Path(task["attempt"]),OUT/f"supervisor{cfg_lane}/config.json",snapshot_sources=False)
        return start_episode(task,row,cfg_lane)
    return queue.perform(task,row,cfg_lane)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with ExitStack() as stack:
        lock=stack.enter_context((OUT/"queue.lock").open("a"))
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        rows=prepare()
        # The previous experiment finishes its in-flight work before resources transfer.
        prev=ROOT/"outputs"/PREVIOUS.relative_to(ROOT/"experiments")
        def can_dispatch(role):
            return role=="navigation" or (prev/"paused_for_full100.txt").is_file()
        slots=queue.gpu_pools(stack)
        for number in range(1,ROUNDS+1):
            if number<ROUNDS and (rounds.version(number)/"revision.json").is_file():
                continue
            state=queue.run_round(number,rows,[],slots,total_rounds=ROUNDS,execute=execute,can_dispatch=can_dispatch)
            if number<ROUNDS:
                save(OUT/"status.json",dict(state,phase="updating_memory"))
                for retry in range(3):
                    try:
                        rounds.evolve(number,OUT/f"round_{number}",rows,model="gpt-6.2-astra",effort="xhigh",from_start=True)
                        break
                    except Exception:
                        if retry==2:raise
                        time.sleep(5)
        save(OUT/"status.json",dict(state,phase="completed_models_resident"))
        while True:time.sleep(60)


if __name__=="__main__":
    try:main()
    except Exception:
        save(OUT/"queue_error.json",dict(reason=traceback.format_exc(),at=now()))
        raise
