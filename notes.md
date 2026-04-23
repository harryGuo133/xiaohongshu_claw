# V2 Gap Analysis Notes

## Working Assumption

Use the repository's own blueprint and implementation plan as the target definition of v2, then compare code reality against that target.

## Findings

- README claims Phase 1 done and later phases pending, which broadly matches the code more than the older audit doc.
- The codebase implements a meaningful vertical slice:
  - schedule/session CRUD
  - richer content session state history
  - AI-oriented Layer 2/3 modules
  - perception and learning endpoints
  - Dockerized local environment
- Several capabilities are still simulated rather than production-real:
  - perception snapshots mostly use random/generated data
  - publish flow is fallback simulation, not real dispatcher execution
  - learning outputs are heuristic and lightweight
  - frontend is still a recovery console
- Local `data/app.db` only contains legacy core tables, while models define additional tables such as `perception_snapshots`, `topic_records`, and `patterns`.

## Estimated Readiness

- Not early prototype anymore.
- Not near feature-complete v2 either.
- Best estimate: around 55% to 65% of v2 by architecture coverage, closer to 45% to 55% by production readiness.
