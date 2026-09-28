---
description: Compose every trigger, then critique the weakest messages against the judge rubric
---
1. Run `make review DATA=${ARGUMENTS:-magicpin-ai-challenge/dataset}` and read `out/review.md`.
2. Score each message 0-10 on: specificity, category fit, merchant fit, trigger relevance ("why now"),
   engagement compulsion — the rubric in `magicpin-ai-challenge/challenge-brief.md` §8.
3. List the 5 weakest messages with the dimension that drags each down and why.
4. Propose GENERAL fixes (playbook guidance, prompt wording, a new derived fact in `facts.py`,
   a template improvement) — never a special case for one trigger id.
5. Implement the fixes, run `make test`, re-run the review and show before/after for those 5.
