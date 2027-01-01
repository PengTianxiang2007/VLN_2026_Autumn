"""Per-ID failure handling, installed only inside a single v004 simulator client."""
from contextlib import contextmanager
import threading
import traceback
from types import SimpleNamespace

from scripts import run_parallel_branch as scoring
from scripts.evo_workers import save, utc
from scripts.v3b_pool import workers
from transport import ServiceTierMismatch

_local = threading.local()


def review(folder, attempt, reason):
    marker = folder/'review.json'
    if not marker.exists():
        save(marker, dict(utc=utc(), attempt=attempt.name, reason=reason))
    return False


def can_attempt(out, folder):
    """Requires worker.lock. Preserve the original cap and evidence for uncertain writes."""
    if (folder/'scored.json').exists() or (folder/'review.json').exists():
        return False
    attempts = sorted(folder.glob('attempt-*'))
    for attempt in attempts:
        failure = attempt/'failure.json'
        if any((attempt/p).exists() for p in ('policy_failure.json', 'result.json')):
            return review(folder, attempt, 'incomplete_commit')
        if not failure.exists() and scoring.interrupted_request(attempt):
            detail = dict(utc=utc(), error='InterruptedRequest', retryable=True,
                          reason='network', recovered_from_logs=True)
            start, end = scoring.failure_times(attempt, detail)
            if start is not None:
                detail['start'] = start
            if end is not None:
                detail['end'] = end
            save(failure, detail)
        if not failure.exists():
            return review(folder, attempt, 'unconfirmed_interruption')
        detail = scoring.read(failure)
        if detail.get('retryable') is not True or detail.get('reason') in scoring.POLICY_FAILURES:
            return review(folder, attempt, 'unclassified_failure')
    return len(attempts) < scoring.EPISODE_ATTEMPTS


def record_interruption(out, attempt, exc, detail):
    folder = attempt.parent
    committed = (folder/'scored.json').exists()
    partial = (attempt/'result.json').exists() or (attempt/'policy_failure.json').exists()
    retry = scoring.retryable(exc) and not partial and not committed
    detail['retryable'] = retry
    if isinstance(exc, ServiceTierMismatch):
        detail['reason'] = 'transient_provider_tier_mismatch'
    elif isinstance(exc, scoring.CodexFailure) and retry:
        detail['reason'] = str(exc)
    # A late logging exception can follow an atomic scored.json commit.
    if not committed:
        save(attempt/'failure.json', detail)
        if not retry:
            review(folder, attempt, 'incomplete_commit' if partial else type(exc).__name__)
    _local.recorded = (folder, exc)
    return retry


def protected_claim(original):
    @contextmanager
    def claim(folder):
        with original(folder) as available:
            _local.recorded = None
            try:
                yield available
            except Exception as exc:
                event = _local.recorded
                # workers.drive has already run agent.abort and nav.release here.
                # Cleanup faults and unrecorded errors must retire this client.
                if not available or event is None or event[0] != folder or event[1] is not exc:
                    raise
                print(utc(), 'isolated', folder.name, type(exc).__name__, flush=True)
                traceback.print_tb(exc.__traceback__)
            finally:
                _local.recorded = None
    return claim


def install():
    if workers.shared is scoring:
        workers.shared = SimpleNamespace(can_attempt=can_attempt, record_interruption=record_interruption)
        workers.claim = protected_claim(workers.claim)
