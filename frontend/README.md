# Vietnamese legal research workspace on main

[Install V2 from the repository root](../README.md). The tested frontend uses Node 22.23.1 and npm 10.9.8. With the V2 data prepared, run these commands inside `frontend`.

```powershell
npm.cmd ci
npm.cmd run build:v2
```

The build copies source and configuration into an isolated folder under `.cache`, exports the Next.js application and writes the selected folder name to `.cache/workspace.txt` on success. Restart `python -m v2` from the repository root in the prepared environment. FastAPI serves the workspace and its relative `/api` routes at [127.0.0.1:8102](http://127.0.0.1:8102). No frontend secrets or environment file are required.

Rebuild after changing `src/`. The standalone Next.js commands and `.env.example` target the legacy backend on port 8000. V2 expects the UI and API to share an origin. `python -m v2 --api-only` is intended for direct API clients.

See [release verification and limitations](../v2/README.md#release-verification-on-14-december-2026) before running the optional live browser test. It uses Chrome, an active service, a configured 9Router provider and a test database. The normal build makes no model calls.

## Interactive Criminal Code index

**Mục lục** searches all 410 headings in the pinned corpus by article number or accent-insensitive title. Entering an explicit number such as `Điều 173` in a draft also selects the article locally. Use the previous and next buttons to browse in order. Drag to tilt, zoom with the controls or reset to Điều 59. Click a page to read the indexed text and open its source PDF. The centered article button provides keyboard access to the reader. The brand returns home and keeps the draft.

The left page previews the selected article. The right previews its first linked article, or a neighboring article when there are no indexed outgoing links. The diagram groups direct targets by article and can follow a second step from a linked clause. For example, Điều 59 cites khoản 1 and khoản 2 Điều 54, and khoản 1 Điều 54 cites khoản 1 Điều 51. Select a node to inspect the reference in **Bản đồ dẫn chiếu**. Use the map's source selector to explore individual paths.

The map contains 34 resolved references from 20 source locations. It is a static corpus index, independent of retrieval mode. Absence of an arrow does not establish absence of a legal relationship. The diagram does not show which links a particular answer used. The reader displays indexed text in document order, not a facsimile. Điều 292 has only a heading in this index. Check the linked PDF for the original wording and layout.

The answer appears before the grouped source index. The server supplies section headings, lists, comparison tables and source excerpts when applicable. Inline markers, including those inside table cells, open the exact returned passages and PDF links in the desktop pane or mobile dialog. **Lịch sử** opens saved conversations. Retrieval mode and provider remain available in the composer and settings.

The snapshot includes the release fingerprint. After changing the corpus, run the following from the repository root, review the diff and diagram layouts, check the introductory example, then rebuild and restart V2.

```powershell
python -m frontend.export_references
git diff -- frontend/src/components/chat/references.json frontend/src/components/chat/readings.json
```

The book and article text load separately from search. Three.js projects curved pages onto Canvas 2D without a WebGL dependency. Drawing runs on changes, drag, resize and short GSAP transitions. Reduced motion skips page turns and animated path drawing. The searchable list and original PDF links stay available independently. Source Serif 4 and Be Vietnam Pro are bundled locally.

For a Chrome check using local excerpt mode, start a test instance with a separate history database. In a second terminal inside `frontend`, set the port to match that instance. The test creates temporary conversations and deletes only the IDs it owns.

```powershell
$env:V2_PORT = "8104"
npm.cmd run smoke:v2 -- --local
```

The default port is 8102 when the variable is unset. Omitting `--local` expects 9Router as the default. The first question requests live generation. The subsequent exact clause lookup bypasses generation. The mobile reference check explicitly selects the local provider.
