---
description: Add support for a new trigger kind end to end
---
New trigger kind: $ARGUMENTS

Follow "Adding a new trigger kind" in CLAUDE.md:
1. Add a `Playbook` in `app/playbooks.py` (and aliases in `KIND_ALIASES` if the kind has variants).
2. Add a grounded template in `app/templates.py`, register it, and add a `deliverable()` branch if a
   "yes" should hand over something specific.
3. Add any computed fact the message needs to `derived_section()` in `app/facts.py`.
4. Add a seed-style trigger for it in a test (see `tests/test_contract.py`) and run `make test`.
Every number the template prints must come from the FactSheet — the grounding test enforces it.
