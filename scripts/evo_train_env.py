"""Scene-disjoint training split for the EvoRecoveryNav controller.

Match the released R2R observation and action conventions. Resolve only the train
scene directory differently, leaving all existing validation workers untouched.
"""
from contextlib import contextmanager
from pathlib import Path
import os

from core.evo_recovery.experts import Experts
from core.evo_recovery.habitat import World
from core.evo_recovery.service import reserve
from core.paths import model_root,resource_root
from scripts.evo_workers import save,utc


@contextmanager
def segment_only():
    """Disable a legacy, unused RxR reference reader in the frozen segment adapter.

    VLNEvaluator normally imports trajectory labels for its own nDTW report even
    when it is only asked for action plans. Scope this to its module binding and
    constructor. Do not change gzip, the simulator, datasets, or scoring code.
    """
    from io import StringIO
    from types import SimpleNamespace
    import streamvln_eval_rxr as evaluator
    original=evaluator.gzip
    skipped=[]
    def without_metrics(path,mode):
        if mode!='rt' or Path(path).name!='val_unseen_guide_gt.json.gz':
            raise RuntimeError('Unexpected adapter input in inference-only mode')
        skipped.append(Path(path).name)
        return StringIO('{}')
    evaluator.gzip=SimpleNamespace(open=without_metrics)
    try:
        yield
        assert skipped==['val_unseen_guide_gt.json.gz'],skipped
    finally:
        evaluator.gzip=original


def drop_metrics(expert):
    assert expert.policy.gt_by_episode=={}
    del expert.policy.gt_by_episode
    print('SEGMENT ONLY: optional RxR metric references disabled',flush=True)


def assemble(ids,seed=100):
    import habitat
    from streamvln_eval_rxr import get_habitat_config
    assets=resource_root()/'assets/StreamVLN'
    cfg=get_habitat_config(str(model_root('streamvln')/'config/vln_r2r.yaml'))
    with habitat.config.read_write(cfg):
        h=cfg.habitat
        h.dataset.split='train'
        h.dataset.data_path=str(assets/'r2r/{split}/{split}.json.gz')
        h.dataset.scenes_dir=str(assets/'evo_train')
        h.seed=seed
        h.simulator.habitat_sim_v0.gpu_device_id=0
        h.environment.max_episode_steps=500
    ds=habitat.make_dataset(h.dataset.type,config=h.dataset)
    lookup={str(e.episode_id):e for e in ds.episodes}
    if len(lookup)!=10819 or len(set(ids))!=len(ids):raise ValueError('Expected unique R2R-train tasks')
    ds.episodes=[lookup[e] for e in ids]
    for name in set(t.scene_id for t in ds.episodes):
        src=Path(name)
        if not src.is_file() or not src.with_suffix('.navmesh').is_file():raise FileNotFoundError(name)
        assert src.relative_to(assets/'evo_train').parts[0]=='mp3d'
    return cfg,ds


@contextmanager
def training_worlds(args,ids,out):
    status=out/f'worker-{args.gpu}-{os.getpid()}.json'
    info=dict(gpu=args.gpu,pid=os.getpid(),started=utc(),expert=args.expert,split='train',seed=100)
    def progress(phase,**kw):save(status,dict(info,utc=utc(),phase=phase,**kw))
    with reserve(args.gpu,35000):
        progress('loading')
        try:
            import habitat
            import torch
            cfg,ds=assemble(ids)
            lookup={str(e.episode_id):e for e in ds.episodes}
            with segment_only():expert=Experts(args.expert,100)
            drop_metrics(expert)
            model=expert.policy.model
            assert not model.training and all(str(p.device)=='cuda:0' and not p.requires_grad for p in model.parameters())
            info.update(devices=['cuda:0'],parameters=sum(p.numel() for p in model.parameters()),
                        uuid=os.environ['CUDA_VISIBLE_DEVICES'])
            with habitat.Env(config=cfg,dataset=ds) as env:
                expert.env=env
                def world(e):return World(env,lookup[e],100)
                progress('ready')
                yield world,expert,progress
        except BaseException as exc:
            progress('interrupted',error=repr(exc)[:400])
            raise
        else:progress('completed',peak_mib=round(torch.cuda.max_memory_allocated()/2**20))
