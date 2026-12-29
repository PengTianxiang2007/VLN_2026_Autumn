"""Exercise queue resume, the third supervisor and delayed memory without CUDA."""
from concurrent.futures import Future
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import success_run as run
from third_supervisor import NAV_GPUS


class InlinePool:
    def submit(self, fn, *args):
        result = Future()
        result.set_result(fn(*args))
        return result


class ThreeLanesTest(unittest.TestCase):
    def test_resume_and_wait_only_for_recovery(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(run.queue, "OUT", Path(tmp)), \
                patch.object(run.rounds, "OUT", Path(tmp)):
            run.rounds.initial_bank()
            rd = Path(tmp) / "round_1"
            rows = [dict(case=f"episode-{i}", episode_id=str(i), instruction="Find a chair.",
                         baseline=dict(success=0, spl=0)) for i in range(5)]

            def score(row):
                run.save(rd / row["case"] / "score.json", dict(case=row["case"], episode_id=row["episode_id"],
                         seed=100, original=row["baseline"], success=0, spl=0))

            score(rows[0])
            task = run.queue.new_task(rd, rows[1], None)
            run.save(Path(task["attempt"]) / "stage.json",
                     dict(task, phase="queued", role="recovery", index=1, supervisor=2))
            ready, calls = Future(), []

            def execute(task, row, lane):
                calls.append((task["role"], task["case"], lane))
                if len(calls) == 3:
                    ready.set_result(None)
                score(row)

            slots = [dict(id=i, role="navigation", gpu=gpu, pool=InlinePool())
                     for i, gpu in enumerate(NAV_GPUS)]
            slots.append(dict(id=3, role="recovery", gpu=4, pool=InlinePool()))
            state = run.queue.run_round(1, rows, [], slots, execute=execute, memory_future=ready)
            self.assertEqual(state["limits"], dict(navigation=3, recovery=1))
            self.assertEqual(calls, [("navigation", "episode-2", 0), ("navigation", "episode-3", 1),
                                     ("navigation", "episode-4", 2), ("recovery", "episode-1", 2)])
            self.assertEqual(state["current"]["scored"], 5)


if __name__ == "__main__":
    unittest.main()
