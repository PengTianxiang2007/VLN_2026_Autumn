"""Official InternNav DualVLN weights and inference. No training or simulation imports."""
from importlib.util import find_spec
from pathlib import Path
import re
import sys
from threading import Lock

import numpy as np
import torch

from core.paths import resource_root


def internnav():
    # The installed inference-only source tree leaves out the optional training,
    # Isaac and NavDP package registries. Load only the published nextdit path.
    upstream = resource_root() / 'software/dualvln/upstream'
    sys.path.insert(0, str(upstream))
    try:
        from internnav.model.basemodel.internvla_n1 import internvla_n1_arch as arch
        from internnav.model.basemodel.internvla_n1.internvla_n1 import InternVLAN1ForCausalLM
        from internnav.model.utils.vln_utils import split_and_clean, traj_to_actions
    finally:
        sys.path.pop(0)
    if upstream not in Path(arch.__file__).resolve().parents:
        raise ImportError('Unexpected InternNav installation')
    arch.MODEL_PATH_TO = str(resource_root() / 'models/Depth-Anything-V2-Metric-Hypersim-Small')
    return InternVLAN1ForCausalLM, split_and_clean, traj_to_actions


class DualModel:
    def __init__(self, attention='auto'):
        from transformers import AutoProcessor
        model_class, self.split, self.decode_actions = internnav()
        weights = resource_root() / 'models/InternVLA-N1-DualVLN'
        if attention == 'auto':
            attention = 'flash_attention_2' if find_spec('flash_attn') else 'sdpa'
        self.attention = attention
        self.processor = AutoProcessor.from_pretrained(str(weights), local_files_only=True)
        self.model, info = model_class.from_pretrained(
            str(weights), torch_dtype=torch.bfloat16, local_files_only=True,
            attn_implementation=attention, device_map={'': 'cuda:0'}, output_loading_info=True)
        if info['missing_keys'] or info['mismatched_keys'] or info['error_msgs']:
            raise RuntimeError(f'Incomplete DualVLN checkpoint: {info}')
        if self.model.config.system1 != 'nextdit_async':
            raise ValueError('Expected the complete DualVLN nextdit_async checkpoint')
        self.model.eval().requires_grad_(False)
        if {str(p.device) for p in self.model.parameters()} != {'cuda:0'}:
            raise RuntimeError('DualVLN must be fully resident on its navigation GPU')
        self.device = self.model.device
        self.sampling = Lock()

    def generator(self, seed):
        return torch.Generator(device=self.device).manual_seed(seed)

    @torch.no_grad()
    def ground(self, messages, prompt, images):
        # A down-view follow-up adds just one image to the ongoing chat.
        current = iter(images[-1:] if messages else images)
        content = [dict(type='image', image=next(current)) if part == '<image>'
                   else dict(type='text', text=part) for part in self.split(prompt)]
        messages.append(dict(role='user', content=content))
        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=[text], images=images, return_tensors='pt').to(self.device)
        self.model.rope_deltas = None
        ids = self.model.generate(**inputs, max_new_tokens=128, do_sample=False, use_cache=True,
                                  past_key_values=None, return_dict_in_generate=True).sequences
        reply = self.processor.tokenizer.decode(ids[0, inputs.input_ids.shape[1]:],
                                                skip_special_tokens=True)
        latents = None
        if re.search(r'\d', reply):
            latents = self.model.generate_latents(ids, inputs.pixel_values, inputs.image_grid_thw)
        return reply, latents

    @torch.no_grad()
    def trajectory(self, latents, goal, current, generator):
        # nextdit_async consumes the two RGB images. Depth is only used by NavDP.
        images = np.stack([np.asarray(im.resize((224, 224))) for im in (goal, current)])
        pair = (torch.from_numpy(images).to(torch.bfloat16) / 255).unsqueeze(0).to(self.device)
        # Upstream generate_traj uses randn_tensor(generator=None). Install the
        # session's stream just for this call, even after a cross-resident handoff.
        with self.sampling, torch.random.fork_rng(devices=[self.device.index]):
            torch.cuda.set_rng_state(generator.get_state(), self.device)
            sample = self.model.generate_traj(latents, pair)
            generator.set_state(torch.cuda.get_rng_state(self.device))
        return self.decode_actions(sample)
