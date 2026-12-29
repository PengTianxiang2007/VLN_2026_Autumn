"""Verified compact Qwen4 candidates for the live experiment; BF16 is not a fallback."""
from common import BASE, HERE, load
from replay import engine_config

VARIANTS={
    'fp8':dict(repo='Qwen/Qwen4-35B-A3B-FP8',tp=2,minimum=35500,files=55,
        revision='1623208f20f76a96b7dce76d49d847a39e6024d7',nbytes=60201790988),
    'awq':dict(repo='chuanSir/Qwen4-35B-A3B-AWQ-W4A16',tp=1,minimum=40400,files=31,
        revision='23263b787f94d5671c817c06a55d08437b085576',nbytes=37987065021),
}

def ready(key):
    meta=VARIANTS[key]
    name=meta['repo'].split('/')[-1]
    path=BASE/'resources/models'/name
    cache=BASE/'resources/cache/modelscope-downloads'/name
    checks=cache/'verified.sha256'
    if not checks.exists():return False
    files=[f for f in load(cache/'snapshot.json')['Data']['Files'] if f['Type']=='blob']
    assert len(files)==meta['files'] and sum(f['Size'] for f in files)==meta['nbytes']
    assert checks.read_text().splitlines()==[f['Sha256']+'  '+f['Path'] for f in files]
    assert all((path/f['Path']).stat().st_size==f['Size'] for f in files)
    cfg=load(path/'config.json')
    assert not cfg['language_model_only'] and cfg['vision_config']
    assert cfg['quantization_config']['quant_method']==('fp8' if key=='fp8' else 'compressed-tensors')
    return True

def config(key):
    meta=VARIANTS[key]
    assert ready(key)
    opts=engine_config(meta['tp'],1)
    opts.update(model=str(BASE/'resources/models'/meta['repo'].split('/')[-1]),
        kv_cache_memory_bytes=(2048 if key=='fp8' else 1280)*1024**2,
        gpu_memory_utilization=(0.68 if key=='fp8' else 0.81))
    return opts
