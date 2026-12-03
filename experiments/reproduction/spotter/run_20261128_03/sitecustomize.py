"""Record client-observed completion duration and server usage for this run only."""
import os
import sys

if os.environ.get('SPOTTER_TIMING_DIR') and os.path.basename(sys.argv[0]) in ('screen_window.py', 'qwen_call.py'):
    import json
    import time
    import urllib.request
    from spotter_time import record

    _open = urllib.request.urlopen

    def counters(url):
        names = ('time_to_first_token_seconds_count', 'time_to_first_token_seconds_sum',
                 'request_prefill_time_seconds_sum', 'request_decode_time_seconds_sum',
                 'request_queue_time_seconds_sum')
        try:
            with _open(url.split('/v1/')[0] + '/metrics', timeout=2) as res:
                lines = res.read().decode().splitlines()
            result = {}
            for name in names:
                values = [float(line.split()[-1]) for line in lines if line.startswith('vllm:'+name+'{')]
                if values:
                    result[name] = sum(values)
            return result
        except (ValueError, OSError):
            return {}

    def timed_open(req, *args, **kwargs):
        if not getattr(req, 'full_url', '').endswith('/chat/completions'):
            return _open(req, *args, **kwargs)
        def option(name):
            return sys.argv[sys.argv.index(name)+1] if name in sys.argv else None
        context = dict(caller=os.path.basename(sys.argv[0]), output=option('--out'),
                       image=option('--montage') or option('--image'), cwd=os.getcwd())
        before = counters(req.full_url)
        start = time.perf_counter()
        context['call_id'] = f'{os.getpid()}-{time.monotonic_ns()}'
        record('qwen_http_start', start, **context)
        try:
            response = _open(req, *args, **kwargs)
        except Exception as exc:
            record('qwen_http_error', start, error=type(exc).__name__, **context)
            raise
        read = response.read
        def timed_read(*args, **kwargs):
            data = read(*args, **kwargs)
            http_s = time.perf_counter() - start
            http_end = time.time()
            usage = json.loads(data).get('usage')
            after = counters(req.full_url)
            diff = {k: after[k]-before[k] for k in before.keys() & after.keys()}
            single = diff.get('time_to_first_token_seconds_count') == 1
            record('qwen_http', start, **context, usage=usage, http_s=http_s, http_end=http_end, server_seconds=diff if single else None)
            return data
        response.read = timed_read
        return response
    urllib.request.urlopen = timed_open
