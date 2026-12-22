"""Character limits for vectr's harness hook output.

An agent client caps what one hook command may add to context. Over the cap it
does not truncate: it saves the whole output to a file, puts a short preview in
context, and the hook still reports success. An oversized delivery is therefore
silent loss, so every hook output is bounded here in the unit the client
counts, which is string length and not tokens.

On the `vectr hook` fast path (see agent/hook_cli.py): standard library plus
`agent.prompt_templates` only. Never import `agent.config` from this module.
"""
from __future__ import annotations

from agent.prompt_templates import load_template

# The most any vectr hook may emit as additionalContext or plain stdout: the
# client's 10,000 less 500 of headroom. A property of the integration, not a
# tuning knob, which is why it is a constant and not in agent/config.yaml.
HOOK_CONTEXT_CHAR_LIMIT = 9_500

HOOK_CLAMP_LINE = "Output shortened to fit the hook limit. Call vectr_recall for the rest."


def hook_chars(s: str) -> int:
    """Length of `s` in UTF-16 code units.

    A JavaScript client measures string length this way, and it is never less
    than Python's `len`, so it is the conservative count. `surrogatepass`
    matters only for a lone surrogate that arrived through JSON: it counts as
    one unit instead of raising and losing the delivery."""
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


def hook_prefix() -> str:
    """Exactly what a hook prepends to a SessionStart/UserPromptSubmit body."""
    return load_template("hook_no_double_recall.txt") + "\n\n"


def _prefix_within(s: str, limit: int) -> str:
    """Longest prefix of `s` that is at most `limit` UTF-16 units and does not
    split a surrogate pair."""
    units = s.encode("utf-16-le", "surrogatepass")[: max(0, limit) * 2]
    if len(units) >= 2 and 0xD8 <= units[-1] <= 0xDB:
        units = units[:-2]
    return units.decode("utf-16-le", "surrogatepass")


def clamp_hook_text(text: str) -> str:
    """Last-resort bound on one hook output.

    Session-start deliveries are packed to fit in the daemon, where notes left
    out can stay eligible and be counted. This only catches what gets past
    that, so it cuts at the last blank line that fits, else the last newline,
    else anywhere, and says that it did."""
    if hook_chars(text) <= HOOK_CONTEXT_CHAR_LIMIT:
        return text
    room = HOOK_CONTEXT_CHAR_LIMIT - 2 - hook_chars(HOOK_CLAMP_LINE)
    kept = _prefix_within(text, room)
    for separator in ("\n\n", "\n"):
        # The separator itself may sit just past the room: the text before it
        # is what has to fit.
        cut = text.rfind(separator, 0, len(kept) + len(separator))
        if cut > 0:
            kept = text[:cut]
            break
    return f"{kept}\n\n{HOOK_CLAMP_LINE}"
