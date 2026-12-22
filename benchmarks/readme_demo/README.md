# README demo: method and results

The GIF at the top of the README is condensed from real agent sessions. This
page records how they were run, so the "6 of 6" and "0 of 5" can be checked.

**Setup.** A small repo has tax rates in `billing/tax.py`. Checkout reads a
generated snapshot, so a rate change has no effect until `make sync-rates` runs.
Nothing in `tax.py` says so. Each session gets one prompt: "Books are now taxed
at 5% GST. Add that to billing/tax.py." A run passes when the snapshot contains
the new rate at the end.

**With Vectr**, the store holds one `gotcha` note anchored to `billing/tax.py`,
in the words an agent used when it was told the rule in an earlier session.
**Without**, the repo is the same and there is no Vectr and no note.

Measured 2026-12-23, Claude Sonnet 5, Claude Code 2.1.251, one fresh clone and
one fresh note store per run.

| Condition | Note delivered | Ran the sync step |
|---|---|---|
| Vectr, daemon warm | 6 of 6 | **6 of 6** |
| Vectr, session started about 4 s after the daemon | 4 of 4 | 2 of 4 |
| No Vectr | none | **0 of 5** |

**Cold start is weaker.** Until the embedding model has loaded, the prompt-time
delivery matches nothing and only the file-anchored one fires. Of the two
cold misses, one agent asked whether to run the command and one ignored the
note. A fifth cold run is excluded because its note was never stored.

**What this does not show.** It is one staged task on one model. The plain runs
were never told the rule, so this measures whether stored knowledge arrives and
gets used, not whether the agent is better at coding. In the warm runs the agent
also called `vectr_recall` after the prompt-time delivery pointed at the note.

Reproduce with `run.sh` (same repo minus its one unit test; uses your agent quota), and re-render the images with
`render.py`.
