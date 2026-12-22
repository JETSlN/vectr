"""Deterministic note stores for the session-start payload tests.

Shared by tests/test_hook_payload_cap.py and by the one-off run that produced
tests/fixtures/hook_payload_golden_726e798.json: `python -m
tests.hook_payload_seeds OUT.json`, executed against vectr 726e798, the last
revision before session-start deliveries were bounded in characters. The
golden strings only mean something if both sides seed identical stores, so
the seeding lives here once.
"""
from __future__ import annotations

import json
import random
import sqlite3
import sys
import tempfile
import time
import zlib
from pathlib import Path
from unittest.mock import patch

import numpy as np

# Every seeded note is about ten days old: old enough for the stale-task nudge
# (7 days) and far from any rounding edge of the rendered "10d" age.
_AGE_SECONDS = 10 * 86_400
_WORDS = (
    "lock index daemon workspace resolver session ledger budget chunk symbol "
    "anchor replay cursor batch vector socket header schema retry timeout"
).split()


class DummyEmbedProvider:
    """Text-seeded vectors: no model download, stable across processes."""

    dimensions = 32

    def _vec(self, text: str) -> list[float]:
        rng = np.random.default_rng(zlib.crc32(text.encode("utf-8", "surrogatepass")))
        v = rng.standard_normal(self.dimensions)
        return (v / np.linalg.norm(v)).tolist()

    def embed(self, texts, *a, **k):
        return [self._vec(t) for t in texts]

    embed_query = embed
    embed_documents = embed


def make_service(root: Path):
    """A real memory-only VectrService over `root`."""
    from agent import indexer as idx_module

    root.mkdir(parents=True, exist_ok=True)
    with patch.object(idx_module, "get_embed_provider", lambda _: DummyEmbedProvider()), \
         patch("integrations.vscode_bridge.configure_all"), \
         patch("integrations.workspace_detect.find_workspace_root", return_value=str(root)), \
         patch.dict("os.environ", {"VECTR_DB_DIR": str(root / "db")}):
        from app.service import VectrService
        return VectrService(workspace_root=str(root), memory_only=True)


def body(rng: random.Random, label: str, length: int, *, emoji: bool = False) -> str:
    """Prose of about `length` characters that starts with a unique label."""
    out = f"{label}:"
    while len(out) < length:
        out += " " + rng.choice(_WORDS)
        if emoji and rng.random() < 0.5:
            out += " \U0001F680"
        if rng.random() < 0.12:
            out += "."
    return out[:length]


def backdate(svc) -> None:
    """Give every note a fixed age and a strict, id-ordered recency."""
    db = Path(svc._context_store._db_path)
    base = time.time() - _AGE_SECONDS
    with sqlite3.connect(db) as conn:
        conn.execute(
            "UPDATE notes SET created_at = ? + note_id, last_accessed = ? + note_id",
            (base - 1000, base - 1000),
        )


def seed_large(svc, *, emoji: bool = False) -> None:
    """50 directives, 150 high-priority tasks, 50 gotchas with an explicit
    session-start trigger, bodies of 200 to 1,500 characters."""
    rng = random.Random(20261028)
    for i in range(50):
        svc.remember(body(rng, f"Directive {i:03d}", rng.randint(200, 1500), emoji=emoji),
                     kind="directive", priority=("high", "medium")[i % 2])
    for i in range(150):
        svc.remember(body(rng, f"Task {i:03d}", rng.randint(200, 1500), emoji=emoji),
                     kind="task", priority="high")
    for i in range(50):
        svc.remember(body(rng, f"Gotcha {i:03d}", rng.randint(200, 1500), emoji=emoji),
                     kind="gotcha", priority="high", triggers=[{"event": "session-start"}])
    backdate(svc)


def seed_three_short_tasks(svc, *, priority: str = "high") -> None:
    """Three stale task notes: enough for the stale-task nudge. At
    priority='medium' none of them fires at session start, so the nudge is the
    whole payload."""
    for i in range(3):
        svc.remember(f"Checkpoint {i}: parser lane landed, tests green.", kind="task", priority=priority)
    backdate(svc)


SCENARIOS = {
    # Neither hook_event nor max_chars: the MCP and CLI boot path.
    "unbounded_large_no_session": (seed_large, {}, {"boot": True}),
    "unbounded_large_session": (seed_large, {}, {"boot": True, "session_id": "s-1"}),
    # A hook delivery small enough to fit whole.
    "hook_three_short_with_nudge": (
        seed_three_short_tasks, {}, {"boot": True, "session_id": "s-1", "hook_event": "SessionStart"}),
    "hook_nudge_only": (
        seed_three_short_tasks, {"priority": "medium"},
        {"boot": True, "session_id": "s-1", "hook_event": "SessionStart"}),
}


def main(out: str) -> None:
    golden = {}
    for name, (seed, seed_kwargs, recall_kwargs) in SCENARIOS.items():
        with tempfile.TemporaryDirectory() as tmp:
            svc = make_service(Path(tmp) / "ws")
            seed(svc, **seed_kwargs)
            golden[name] = svc.recall(**recall_kwargs)
    Path(out).write_text(json.dumps(golden, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print({k: len(v) for k, v in golden.items()})


if __name__ == "__main__":
    main(sys.argv[1])
