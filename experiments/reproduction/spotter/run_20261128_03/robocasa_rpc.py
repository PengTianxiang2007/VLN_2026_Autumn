"""Loopback RPC adapter for a single Spotter lane using NVIDIA's native model."""
from spotter_time import record
import argparse
import os
import threading
import time
from pathlib import Path

import numpy as np
from rpc.policy_server_pi05 import create_http_server
from rpc.protocol import InferenceRequest, InferenceResponse


class CosmosService:
    def __init__(self, checkpoint):
        from cosmos_policy.experiments.robot import cosmos_utils
        from cosmos_policy.experiments.robot.robocasa.run_robocasa_eval import PolicyEvalConfig

        self.backend = cosmos_utils
        self.lock = threading.Lock()
        self.config = PolicyEvalConfig(
            config="cosmos_predict2_2b_480p_robocasa_50_demos_per_task__inference",
            ckpt_path=str(checkpoint),
            dataset_stats_path=str(checkpoint.parent / "robocasa_dataset_statistics.json"),
            t5_text_embeddings_path=str(checkpoint.parent / "robocasa_t5_embeddings.pkl"),
            trained_with_image_aug=True, chunk_size=32, num_open_loop_steps=16,
            randomize_seed=False, deterministic=True,
        )
        cosmos_utils.init_t5_text_embeddings_cache(self.config.t5_text_embeddings_path)
        self.stats = cosmos_utils.load_dataset_stats(self.config.dataset_stats_path)
        self.model, _ = cosmos_utils.get_model(self.config)

    def health(self):
        return {"status": "ok", "policy": "cosmos", "backend": "nvidia"}

    def infer(self, payload):
        request = InferenceRequest.from_bytes(payload)
        actions, values, images = [], [], {}
        with self.lock:
            start = time.perf_counter()
            for seed in request.seeds:
                seed_start = time.perf_counter()
                prediction = self.backend.get_action(
                    self.config, self.model, self.stats, request.observation,
                    request.task_description, seed=seed, randomize_seed=False,
                    num_denoising_steps_action=request.num_denoising_steps_action,
                    generate_future_state_and_value_in_parallel=True,
                )
                record("cosmos_seed",seed_start,request_id=str(request.request_id),seed=int(seed))
                actions.append(prediction["actions"])
                values.append(float(prediction["value_prediction"]))
                if request.return_future_images:
                    for key, image in prediction["future_image_predictions"].items():
                        if image is not None:
                            images.setdefault(key, []).append(image)
            elapsed = time.perf_counter() - start
        record("cosmos_request",start,request_id=str(request.request_id),seeds=len(request.seeds))
        return InferenceResponse(
            request.request_id, np.asarray(request.seeds, dtype=np.int64),
            np.asarray(actions, dtype=np.float64), np.asarray(values, dtype=np.float64),
            int(np.argmax(values)), elapsed, {k: np.stack(v) for k, v in images.items()},
        ).to_bytes()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    os.environ["DETERMINISTIC"] = "True"
    service = CosmosService(args.checkpoint.resolve())
    create_http_server("127.0.0.1", args.port, service).serve_forever()
