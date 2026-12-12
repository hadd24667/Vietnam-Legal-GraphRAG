# Vietnamese legal research workspace

[Install V2 from the repository root](../README.md). The tested frontend uses Node 22.23.1 and npm 10.9.8. With the V2 data prepared, run these commands inside `frontend`.

```powershell
npm.cmd ci
npm.cmd run build:v2
```

The build copies source and configuration into an isolated folder under `.cache`, exports the Next.js application and writes the selected folder name to `.cache/workspace.txt` on success. Restart `python -m v2` from the repository root in the prepared environment. FastAPI serves the workspace and its relative `/api` routes at [127.0.0.1:8102](http://127.0.0.1:8102). No frontend secrets or environment file are required.

Rebuild after changing `src/`. The standalone Next.js commands and `.env.example` target the legacy backend on port 8000. V2 expects the UI and API to share an origin. `python -m v2 --api-only` is intended for direct API clients.

See [verification and limitations](../v2/README.md#verification-on-13-december-2026) before running the optional live browser test. It uses Chrome, an active service, a configured 9Router provider and a test database. The normal build makes no model calls.
