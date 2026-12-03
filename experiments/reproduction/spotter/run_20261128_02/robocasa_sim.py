import functools
import time
from pathlib import Path
import cosmos_policy
from recovery_explore import env_service, failure_factory

failure_factory.CONTROLLER_CONFIGS_ABS = (Path(next(iter(cosmos_policy.__path__))) /
    "experiments/robot/robocasa/robocasa_controller_configs.pkl")
from spotter_time import record


def timed(method):
    @functools.wraps(method)
    def call(service, *args, **kwargs):
        start = time.perf_counter()
        try:
            return method(service, *args, **kwargs)
        finally:
            record(method.__name__, start, case=getattr(service, '_env_key', None),
                   step=getattr(service, '_step_count', None))
    return call


# The upstream factory chooses the concrete task class at runtime.
build_env = failure_factory.build_fresh_env
@functools.wraps(build_env)
def build_with_timers(task, **kwargs):
    start = time.perf_counter()
    env, cfg = build_env(task, **kwargs)
    case = (task, kwargs['seed'], kwargs['episode_index'])
    record('build_scene_and_reset', start, case=case)
    def instrument(name):
        original = getattr(env, name)
        @functools.wraps(original)
        def call(*args, **kw):
            begin = time.perf_counter()
            try:
                return original(*args, **kw)
            finally:
                record(name, begin, case=case, step=int(env.timestep))
        setattr(env, name, call)
    for name in ('step', '_check_success'):
        instrument(name)
    return env, cfg

failure_factory.build_fresh_env = build_with_timers
cls = env_service.RecoveryEnvService
for name in ('_raw_step', '_guard_frames', 'render', 'harness_episode_begin', 'harness_advance', 'execute_plan'):
    setattr(cls, name, timed(getattr(cls, name)))
raise SystemExit(env_service.main())
