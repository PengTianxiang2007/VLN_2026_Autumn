"""Standalone native StreamVLN captures. Keep the monitor out of the process."""
import importlib.util,os,sys
from plan import HERE,ROOT,OUT,NATIVE,read,sha,now
def collect(card):
    assert card in ('1','2','3')
    plan=read(HERE/'independent.json')
    for p in [NATIVE,HERE/'native.py',HERE/'plan.py',ROOT/'core/rxr_handoff.py',ROOT/'backbone/streamvln/streamvln/streamvln_eval_rxr.py']:
        assert sha(p)==plan['source'][p.name]
    folder=OUT/'native'/card
    (folder/'scores').mkdir(exist_ok=True,parents=True)
    spec=importlib.util.spec_from_file_location('paired_capture',NATIVE)
    api=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    api.OUT=folder
    api.VIEWS=()  # record only the existing RGB sensor, no extra panorama
    lock,gpu=api.select_gpu(int(card))
    with lock:
        api.setup_environment(gpu)
        import torch
        from core.rxr_handoff import load_policy
        refs=plan['lanes'][card]
        seed=plan['seed']
        api.save(folder/'run.json',dict(start=now(),pid=os.getpid(),gpu=gpu,plan=sha(HERE/'independent.json')))
        print(now(),'loading',card,flush=True)
        evaluator=load_policy(0,seed)
        env,episodes=api.make_environment(evaluator,dict(episodes=refs,seed=seed))
        try:
            intrinsic=evaluator.get_intrinsic_matrix(evaluator.sim_sensors_config.rgb_sensor)
            scored=0
            with torch.inference_mode():
                for i,(ref,ep) in enumerate(zip(refs,episodes),1):
                    assert ep.episode_id==ref['episode_id']
                    p=folder/'scores'/(ep.episode_id+'.json')
                    if not p.exists():
                        raw=api.episode(evaluator,env,ep,dict(ref,streamvln_success=None,streamvln_spl=None),
                                        i,intrinsic,seed,output=folder)
                        raw.pop('streamvln_historical')
                        assert raw['episode_id']==ep.episode_id and raw['seed']==seed
                        api.save(folder/raw['capture']/'result.json',raw)
                        api.save(p,raw)
                    scored+=int(read(p)['scored'])
                    print(now(),'lane',card,'recorded',i,'valid',scored,flush=True)
                    if scored==50:break
            assert scored==50
            api.save(folder/'complete.json',dict(time=now(),recorded=i,scored=scored))
        finally:
            env.close()
if __name__=='__main__':collect(sys.argv[1])
