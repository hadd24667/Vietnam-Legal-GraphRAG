# Vietnamese legal research workspace

[Install V2 from the repository root](../README.md). The tested frontend uses Node 22.23.1 and npm 10.9.8. With the V2 data prepared, run these commands inside `frontend`.

```powershell
npm.cmd ci
npm.cmd run build:v2
```

The build copies source and configuration into an isolated folder under `.cache`, exports the Next.js application and writes the selected folder name to `.cache/workspace.txt` on success. Restart `python -m v2` from the repository root in the prepared environment. FastAPI serves the workspace and its relative `/api` routes at [127.0.0.1:8102](http://127.0.0.1:8102). No frontend secrets or environment file are required.

Rebuild after changing `src/`. The standalone Next.js commands and `.env.example` target the legacy backend on port 8000. V2 expects the UI and API to share an origin. `python -m v2 --api-only` is intended for direct API clients.

See [verification and limitations](../v2/README.md#verification-on-13-december-2026) before running the optional live browser test. It uses Chrome, an active service, a configured 9Router provider and a test database. The normal build makes no model calls.

## Interactive Criminal Code index

**Mục lục** searches 410 headings from the pinned release by article or accent-insensitive title. Choosing an entry rotates the index and exposes its PDF page. Typing an explicit article number such as `Điều 173` in the composer focuses it after a short pause. The index works without a model call and does not send the draft. Select a node, drag to rotate, or use the zoom and reset buttons. The brand returns to the search workspace and keeps the draft.

Each point represents an article. Size reflects the number of indexed text spans under that heading. The flowing strands and positions provide spatial orientation only. Distance has no semantic or legal meaning. Paths between articles are derived from resolved references. Orange highlights outgoing references. The opening view follows Điều 59 to khoản 1 and khoản 2 Điều 54, then khoản 1 Điều 54 to khoản 1 Điều 51. Open **Bản đồ dẫn chiếu** to inspect the exact paths, read a provision, or draft a question.

The map is an index of 34 direct references from 20 source locations, independent of the retrieval mode and any given query. It does not establish completeness or indicate that retrieval used a particular link. The answer view groups returned citation IDs by article. A numbered marker opens the exact passage and its PDF link. **Lịch sử** opens saved conversations. Retrieval mode and provider remain available in the composer and settings.

The snapshot includes the release fingerprint. After changing the corpus, run the following from the repository root, inspect the diff, check the introductory example, then rebuild and restart V2.

```powershell
python -m frontend.export_references
git diff -- frontend/src/components/chat/references.json
```

Three.js loads separately from the search interface. A single WebGL point cloud draws on interaction, resize and short GSAP transitions. Browsers without WebGL 2 use a lighter Canvas 2D projection. The searchable list and original PDF links stay available independently. Reduced motion skips animated flights and drawing. Manrope and Be Vietnam Pro are bundled locally.

For a Chrome check using local excerpt mode, start a test instance with a separate history database. In a second terminal inside `frontend`, set the port to match that instance. The test creates temporary conversations and deletes only the IDs it owns.

```powershell
$env:V2_PORT = "8104"
npm.cmd run smoke:v2 -- --local
```

The default port is 8102 when the variable is unset. Omitting `--local` uses the configured provider for the first two queries.
