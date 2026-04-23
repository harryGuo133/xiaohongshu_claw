# V2 Gap Analysis Plan

## Goal

Analyze the current repository and estimate how far it is from completing "v2".

## Evaluation Dimensions

- Product scope and promised v2 capabilities
- Backend architecture and module completeness
- Data model and state machine completeness
- API surface and orchestration completeness
- Frontend readiness
- Delivery readiness: tests, scripts, deployment, docs consistency

## Status

- [completed] Review docs and implementation plan
- [completed] Inspect backend implementation
- [completed] Inspect frontend implementation
- [completed] Summarize v2 completion estimate and key blockers

## Snapshot

- Docs and code agree that Layer 2/3, richer session state, and knowledge tables exist in code.
- Actual backend still relies heavily on simulated perception, scoring, publishing, and learning logic.
- Frontend remains a recovery console, not the v2 operations cockpit promised by the blueprint.
- Local SQLite file is behind the code-defined schema, indicating migration/runtime-state drift.
