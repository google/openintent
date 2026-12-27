# Agent Guidance

Read [`docs/ai-guidance.md`](docs/ai-guidance.md) before proposing or reviewing any OpenIntent schema change.

## Hard Rules

- **Never hand-edit `oi-wifi.schema.json`.** Edit `release/<version>/models/src/openintent-wifi.yaml` and regenerate with mikefarah `yq` v4.
- **Run `scripts/validate_schema.py` before proposing.** Also check `git diff` on the generated JSON for pre-existing drift.
- **Keep each PR to one schema concern.** Do not fix known deviations incidentally or copy them as precedent.
- **Never propose a schema change without a CI-validated example.** Every new or changed definition must be exercised by a payload under `release/<version>/models/examples/`.
- **Treat `release/1.0.0/` and `docs/model_ideas.md` as read-only history.**
- **Cite public documentation or an export format** for any tool-support claim; otherwise mark it `"unverified – needs maintainer confirmation."`
