"""Original BF16 StreamVLN policy, with decoder weights staged from host RAM."""
import random
from types import SimpleNamespace

from core.paths import model_root, resource_root


def load_policy(gpu, seed):
    import torch
    from accelerate import cpu_offload
    from streamvln_eval_rxr import StreamVLNForCausalLM, VLNEvaluator, transformers

    checkpoint = str(resource_root() / "models/StreamVLN_R2R_v1_3")
    device = torch.device("cuda", gpu)
    torch.cuda.set_device(device)
    random.seed(seed)
    tokenizer = transformers.AutoTokenizer.from_pretrained(checkpoint, model_max_length=4096, padding_side="right")
    model = StreamVLNForCausalLM.from_pretrained(checkpoint, attn_implementation="flash_attention_2",
                                                torch_dtype=torch.bfloat16, low_cpu_mem_usage=False,
                                                config=transformers.AutoConfig.from_pretrained(checkpoint))
    model.model.num_history = 8
    model.requires_grad_(False).eval()
    # Keep the visual tower and embeddings resident. Each decoder block executes
    # on the same GPU; only the storage location between forwards differs.
    layers = model.model.layers
    model.model.layers = torch.nn.ModuleList()
    model.to(device)
    model.model.layers = layers
    for layer in layers:
        cpu_offload(layer, execution_device=device, preload_module_classes=[type(layer).__name__])
    model.reset(1)
    cfg = str(model_root("streamvln") / "config/vln_rxr.yaml")
    return VLNEvaluator(cfg, split="val_unseen", model=model, tokenizer=tokenizer,
                        args=SimpleNamespace(save_video=False, num_history=8, num_future_steps=4, num_frames=32))
