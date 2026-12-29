"""Load just the dataset and its sensor configuration, without initializing a simulator or a policy."""
import csv
from pathlib import Path
import sys,os
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT))
from core.paths import model_environment,model_python,model_root

if '--entered' not in sys.argv:
    env=model_environment('streamvln')
    env['CUDA_VISIBLE_DEVICES']=''
    os.chdir(model_root('streamvln'))
    py=str(model_python('streamvln'))
    os.execve(py,[py,'-Bu',__file__,'--entered'],env)
from scripts.evo_train_env import assemble
from scripts.evo_workers import digest
with (HERE.parent/'run_20261226_34_train/partition.csv').open() as f:rows=list(csv.DictReader(f))[:1536]
cfg,data=assemble([t['eid'] for t in rows])
assert [(r['eid'],r['scene']) for r in rows]==[(str(q.episode_id),Path(q.scene_id).stem) for q in data.episodes]
print(len(data.episodes),len(set(r['scene'] for r in rows)),cfg.habitat.dataset.split,cfg.habitat.dataset.scenes_dir)
# Validate this special case with the real initializer, no weights and no GPU.
import gzip
from types import SimpleNamespace
from scripts.evo_train_env import segment_only,drop_metrics
import streamvln_eval_rxr as evaluator
stub=SimpleNamespace(get_vision_tower=lambda: SimpleNamespace(image_processor=None))
params=SimpleNamespace(save_video=False,num_history=8,num_future_steps=4,num_frames=32)
def watch(event,args):
    if event=='open' and str(args[0]).endswith('guide_gt.json.gz'):
        raise AssertionError('Legacy metric labels read')
sys.addaudithook(watch)
with segment_only():
    policy=evaluator.VLNEvaluator(str(model_root('streamvln')/'config/vln_rxr.yaml'),split='val_unseen',
                                 model=stub,tokenizer=None,args=params)
drop_metrics(SimpleNamespace(policy=policy))
assert not hasattr(policy,'gt_by_episode') and evaluator.gzip is gzip
print('PASS: original module restored and no legacy trajectory lookup')
