---
description: Run the official judge simulator against the bot and fix the weakest dimension
---
1. Make sure the bot is running (`make dev` in another terminal) with `.env` configured.
2. Run `make judge BOT_URL=${ARGUMENTS:-http://localhost:8080}` (reply flows) and
   `make judge-full BOT_URL=...` (scores every message); capture both outputs.
3. Summarise: per-dimension averages, lowest-scoring test pairs, any operational failures
   (timeouts, malformed actions, repeats, URLs).
4. Fix operational failures first, then the lowest dimension — with general changes only.
5. `make test`, re-run the judge, and report the score delta. Log the change in `docs/DECISIONS.md`.
