"""Opt-in v004 client adapter. Retry a rejected service tier before dispatching tools."""
import time

from core import v3b_responses as api
from core.recovery_responses import ResponsesTools
from scripts import run_parallel_branch as scoring


class ServiceTierMismatch(RuntimeError):
    """The final response in the shared send budget had the wrong service tier."""


class CheckedTransport(ResponsesTools):
    def __call__(self, session, key, model, messages, effort, tools):
        last_bad_route = None
        while True:
            before = session.request_attempts
            try:
                return super().__call__(session, key, model, messages, effort, tools)
            except RuntimeError as exc:
                # The frozen transport has already advanced its input cursor, but
                # checks the tier before adding any returned output to history.
                # Re-enter only that transport, preserving the exchange, attempt
                # counter, call-ID cache and every already executed tool result.
                if str(exc) != 'Unexpected Responses service tier' or not self.service_tier:
                    raise
                used = session.request_attempts
                if not before < used <= self.attempts:
                    raise
                if used == self.attempts:
                    raise ServiceTierMismatch('Responses service tier mismatch') from exc

            # One retry on the same route, then advance in its configured order.
            # RoutedSession still counts every HTTP send, including redirects
            # between credentials and retries for unrelated network failures.
            index = getattr(session, 'index', None)
            if index is not None and index == last_bad_route and index + 1 < len(session.routes):
                session.index += 1
                session.failures = 0
            last_bad_route = index
            delay = 2 ** (used - 1)
            if self.on_retry:
                self.on_retry(attempt=used, reason='service_tier_mismatch', delay_s=delay)
            time.sleep(delay)


def install():
    """Call in the evaluation client after importing service and before creating any thread."""
    if api.ResponsesTools is CheckedTransport:
        return
    if api.ResponsesTools is not ResponsesTools:
        raise RuntimeError('Unexpected v004 transport binding')
    api.ResponsesTools = CheckedTransport
    # Reuse record_interruption's existing episode cap and policy-failure guard.
    # Scope this classification to the client's scoring module, not all HTTP code.
    scoring.TRANSPORT_ERRORS += (ServiceTierMismatch,)
