# BLHS Legal GraphRAG Frontend

Modern React/Next.js frontend for Vietnamese Criminal Law GraphRAG system.

## Features

- Vietnamese research workspace with a first-screen question composer
- Conclusion-first answers with clickable citations and a passage reader
- Searchable conversation history with deletion confirmation
- Model selection using the providers and models reported by the backend

## Setup

```bash
npm install
```

## Development

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Build for Production

```bash
npm run build
npm start
```

## Environment Variables

Create `.env.local`:

```
NEXT_PUBLIC_API_URL=http://localhost:8000/api
NEXT_DIST_DIR=.cache/next
```

`NEXT_DIST_DIR` keeps local Next.js output in an ignored directory. The model selector lists models reported by the backend.

## Architecture

- `src/app/` - Next.js App Router pages
- `src/components/` - React components
  - `chat/` - Chat-related components
  - `layout/` - Layout components
- `src/services/` - API service layer
- `src/hooks/` - Workspace state and request handling
- `src/types/` - TypeScript type definitions

## Styling

- Tailwind CSS and shared workspace design tokens in `src/app/tokens.css`
