"""Local launcher preflight for the relay. Never query the personal account."""
from pathlib import Path
from hashlib import sha256

def read_counter(force=False):
    d=Path(__file__).resolve().parents[7]/'codex-recovery'
    cfg=d/'home/config.toml'
    assert all(k in cfg.read_text() for k in ('model_provider = "navigation_relay"','requires_openai_auth = false',
                                               'base_url = "https://api.site/v1"','env_key = "PENG_RECOVERY_RELAY_KEY"'))
    assert not (d/'home/auth.json').exists()
    key=d/'private/relay.key'
    assert key.is_file() and key.stat().st_size and key.stat().st_mode & 0o077==0
    return {p:sha256((d/p).read_bytes()).hexdigest() for p in ('bin/codex-recovery','bin/.codex-recovery-run','home/config.toml')}
