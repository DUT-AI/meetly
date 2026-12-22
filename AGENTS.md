# Meetly Agent Guidelines

Welcome to Meetly! This workspace uses the Antigravity agent system located in `.agents/`.

## Active Customizations
- **Skills Directory**: `.agents/skills/` (20 domain and workflow skills including `cook`, `plan`, `scout`, `fix`, `backend-development`, `frontend-development`, `ui-ux-pro-max`, `ai-multimodal`, `media-processing`, etc.)
- **Rules Directory**: `.agents/rules/`

## Primary Workflow
When developing features, bugfixes, or refactoring:
- **Feature Orchestration**: Activate the `cook` skill (`.agents/skills/cook/SKILL.md`) for end-to-end implementation with review gates.
- **Backend Architecture**: Follow modular monolith standards in `modules/`, using FastAPI, Dishka DI, SQLAlchemy 2.0 Async, and PostgreSQL.
- **Frontend Architecture**: Follow feature-based architecture in `web/src/features/`, using Next.js 14 App Router, TanStack Query v5, TailwindCSS, and Radix UI.
- **Audio & AI Pipeline**: Audio meeting capture, chunking via FFmpeg (`media-processing`), MinIO storage (`storage`), and Gemini Multimodal transcription (`ai-multimodal`).

## Architectural Quality Gate (`deslop-please`)
- Run `make deslop` (or `deslop-please --lang py --allow .deslop-please.allow` and `cd web && deslop-please --lang ts --allow .deslop-please.allow`) after structural changes to ensure no new sloppy code structure is introduced.
- Errors flagged by `deslop-please` must be fixed from **first principles** — do not do mechanical moves or blindly update `.deslop-please.allow` to hide new issues.
- **`module-cycle` & `tangle`**: Identify the intended layer of abstraction and which module belongs at which layer before breaking the cycle.
- **`field-leak` & `shallow-module`**: Question why those fields/functions are exposed, look at usage patterns holistically, and hide implementation details behind a narrow interface.
- **`time-in-test`**: Identify what the test is actually waiting for; wait for that condition directly or inject a controllable clock instead of sleeping or reading wall-clock time.
- When refactoring architectural findings, draw a brief before/after structure diagram so the change in module boundaries is clear.
