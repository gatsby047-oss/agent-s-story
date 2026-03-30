## Deploy Configuration (configured by /setup-deploy)
- Platform: Render
- Production URL: pending-after-first-deploy (private interview repo)
- Deploy workflow: auto-deploy on push when Render secrets are configured
- Deploy status command: HTTP health check
- Merge method: squash
- Project type: web app
- Post-deploy health check: /api/health

### Custom deploy hooks
- Pre-merge: none
- Deploy trigger: automatic on push to main when `RENDER_SERVICE_ID` and `RENDER_API_KEY` are present
- Deploy status: poll production URL until `/api/health` returns `200`
- Health check: `https://<your-render-domain>/api/health`

## Notes
- App entrypoint: `uvicorn app_server:app --host 0.0.0.0 --port $PORT`
- Docker image build/push is enabled only when `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` are present.
- Required secrets for LLM mode: `OPENAI_API_KEY` or `DASHSCOPE_API_KEY`
- The app also works in rules mode without LLM secrets.

## Documentation Sync Rule
- After changing product behavior, startup flow, deployment config, API shape, UI workflow, or output files, update the matching docs immediately.
- Default mapping: user-facing behavior -> `README.md`, deploy changes -> `CLAUDE.md`, AI collaboration rules -> `AGENTS.md`.
