# Vietnamese legal research workspace

[Install V2 from the repository root](../README.md). The tested frontend uses Node 22.23.1 and npm 10.9.8. With the V2 data prepared, run these commands inside `frontend`.

```powershell
npm.cmd ci
npm.cmd run build:v2
```

The build copies source and configuration into an isolated folder under `.cache`, exports the Next.js application and writes the selected folder name to `.cache/workspace.txt` on success. Restart `python -m v2` from the repository root in the prepared environment. FastAPI serves the workspace and its relative `/api` routes at [127.0.0.1:8102](http://127.0.0.1:8102). No frontend secrets or environment file are required.

Rebuild after changing `src/`. The standalone Next.js commands and `.env.example` target the legacy backend on port 8000. V2 expects the UI and API to share an origin. `python -m v2 --api-only` is intended for direct API clients.

See [verification and limitations](../v2/README.md#verification-on-13-december-2026) before running the optional live browser test. It uses Chrome, an active service, a configured 9Router provider and a test database. The normal build makes no model calls.

## Legal Atlas interface

The start page opens the consolidated Criminal Code at a question box. Choose a retrieval mode there or in model settings. Open **Lịch sử** to pin history on a wide screen or show a drawer on a small one. Select a numbered marker or a provision above the answer to read the exact returned passage and open its source. On narrow screens, scroll the provision list horizontally.

**Bản đồ dẫn chiếu** opens the cross-reference browser. Try Điều 59, choose 54/1, then follow its outgoing link to 51/1. Selecting a node displays the provision and its original PDF link. The compose action fills an empty draft for review. It never sends a query by itself. An article heading opens the map for the article when available.

The diagram shows 34 resolved direct references from 20 positions in the frozen V2 release. It describes the indexed text. It cannot establish which edges a specific query traversed or whether all legal relationships have been identified. No server-side graph or retrieval changes are required. The checked-in snapshot includes the release fingerprint. After preparing a new corpus, run the following from the repository root, review the JSON diff, then rebuild and restart V2.

```powershell
python -m frontend.export_references
git diff -- frontend/src/components/chat/references.json
```

The frontend bundles an original AI-generated courthouse engraving in WebP format, a custom SVG book and courthouse mark, local fonts, Lucide icons and GSAP. The illustration is symbolic. The graph uses SVG connectors and native keyboard-accessible buttons. Reduced motion disables animated entry and line drawing.

For a Chrome check using local excerpt mode, start a test instance with a separate history database. In a second terminal inside `frontend`, set the port to match that instance. The test creates temporary conversations and deletes only the IDs it owns.

```powershell
$env:V2_PORT = "8104"
npm.cmd run smoke:v2 -- --local
```

The default port is 8102 when the variable is unset. Omitting `--local` uses the configured provider for the first two queries.
