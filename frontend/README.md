# BLHS Legal GraphRAG Frontend

Modern React/Next.js frontend for Vietnamese Criminal Law GraphRAG system.

## Features

- Beautiful light blue modern UI
- Real-time legal query processing
- Citation display with source information
- Debug panel with detailed timing and focus information
- Model/provider selection
- Responsive design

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
```

## Architecture

- `src/app/` - Next.js App Router pages
- `src/components/` - React components
  - `chat/` - Chat-related components
  - `layout/` - Layout components
- `src/services/` - API service layer
- `src/types/` - TypeScript type definitions

## Styling

- Tailwind CSS for styling
- Light blue color palette: `#4A90E2` primary, `#DCEEFF` soft blue, `#EAF6FF` light sky
- Clean, modern, professional design
