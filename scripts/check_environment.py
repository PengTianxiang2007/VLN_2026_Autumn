"""CPU-only imports, source-origin checks, dataset loading and checkpoint metadata."""
import argparse
import importlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from core.paths import CHECKPOINTS, ensure_data_links, model_environment, model_python, model_root, resource_root


def check(name, benchmark=None):
    import torch
    import transformers
    import habitat
    import habitat_sim
    from transformers import AutoConfig, AutoTokenizer
    checkpoint = CHECKPOINTS[name]
    if name == 'asenavln':
        from backbone.asenavln.evaluation import habitat_config as get_config
        from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
        modules = ['backbone.asenavln.evaluation', 'habitat']
        config_root = model_root('streamvln')
        flash_version = None
    else:
        import flash_attn
        from habitat_baselines.config.default import get_config
        flash_version = flash_attn.__version__
        config_root = model_root(name)
        modules = ['habitat', 'habitat_baselines']
        if name == 'streamvln':
            modules += ['llava', 'model.stream_video_vln', 'streamvln_eval', 'streamvln_eval_rxr']
        else:
            modules += ['qwen_vl.model.modeling_qwen2_5_vl', 'evaluation']
    imports = {}
    for module_name in modules:
        module = importlib.import_module(module_name)
        file = Path(module.__file__).resolve()
        if PROJECT not in file.parents:
            raise RuntimeError('Imported old source: ' + str(file))
        imports[module_name] = str(file.relative_to(PROJECT))
    adapter_path = model_root(name) / 'vlnverse/adapter.py'
    spec = importlib.util.spec_from_file_location('validation_vlnverse_adapter', adapter_path)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    assert callable(adapter.NavigationAgent)
    datasets = {}
    for dataset, expected in [('r2r', 1839), ('rxr', 3669)]:
        if benchmark and benchmark != dataset:
            continue
        config = get_config(str(config_root / 'config' / ('vln_' + dataset + '.yaml')))
        with habitat.config.read_write(config):
            config.habitat.dataset.split = 'val_unseen'
        data = habitat.make_dataset(config.habitat.dataset.type, config=config.habitat.dataset)
        assert len(data.episodes) == expected, (dataset, len(data.episodes))
        scenes = sorted({episode.scene_id for episode in data.episodes})
        for scene in scenes:
            assert Path(scene).is_file(), scene
            assert Path(scene).with_suffix('.navmesh').is_file(), scene
        datasets[dataset] = dict(episodes=len(data.episodes), scenes=len(scenes))
    path = resource_root() / 'models' / checkpoint
    config = AutoConfig.from_pretrained(path, local_files_only=True)
    if name == 'asenavln':
        assert config.architectures == [Qwen3VLForConditionalGeneration.__name__]
        assert config.asena_base_id + config.asena_nav_vocab == config.text_config.vocab_size
        tokenizer = AutoProcessor.from_pretrained(path, local_files_only=True).tokenizer
    else:
        tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
    index = json.loads((path / 'model.safetensors.index.json').read_text())
    shards = sorted(set(index['weight_map'].values()))
    for shard in shards:
        assert (path / shard).is_file(), shard
    return dict(passed=True, backbone=name, python=sys.version, torch=torch.__version__,
                transformers=transformers.__version__, flash_attention=flash_version,
                habitat=habitat.__version__, habitat_sim=habitat_sim.__version__,
                source_imports=imports, datasets=datasets, vlnverse_adapter_import=True,
                checkpoint=dict(path=str(path), model_type=config.model_type,
                                tokenizer_size=len(tokenizer), shards=len(shards)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backbone', choices=CHECKPOINTS, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--benchmark', choices=['r2r', 'rxr'], help='Check only this Habitat dataset')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.output = args.output.resolve()
    if not args.worker:
        ensure_data_links(args.backbone, args.benchmark)
        env = model_environment(args.backbone)
        env['CUDA_VISIBLE_DEVICES'] = ''
        subprocess.run([str(model_python(args.backbone)), str(Path(__file__).resolve()),
                        '--backbone', args.backbone, '--output', str(args.output), '--worker',
                        *(['--benchmark', args.benchmark] if args.benchmark else [])],
                       cwd=model_root(args.backbone), env=env, check=True)
        return
    result = check(args.backbone, args.benchmark)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
