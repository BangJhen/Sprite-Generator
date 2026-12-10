# Git, Commit & Ablation Study Workflow

- After completing a meaningful feature, bugfix, architectural pivot, prompt/model experiment, or documentation update (and after tests/builds pass), create a clean, scoped git commit using Conventional Commits (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:`).
- **Ablation Study Log**: Whenever a change alters the technical approach, model selection, prompting strategy, slicing/post-processing algorithm, or cost/performance trade-off, append a numbered entry (`E<NN>`) to `docs/ABLATION_STUDY.md` (and summarize in `docs/TECH_REPORT_CHANGELOG.md`) in the same commit so the project maintains a complete ablation record for the Tech Report.
- Never commit `.env`, API keys, tokens, `output/`, `output_frames/`, `*.db`, `*.psd`, `node_modules/`, `.next/`, or `.agents/skills/`.
- Push to `origin main` when requested or at logical checkpoints.
