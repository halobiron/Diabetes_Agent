# Healthcare AI Risk Console Web UI

Next.js production frontend for the healthcare risk API.

## Stack

- Next.js App Router
- TypeScript
- Tailwind CSS
- TanStack Query
- Lucide icons
- three.js for the 3D figure and the 100-person crowd (`lib/stage/`), loaded after the form is usable;
  without WebGL the result falls back to a flat 100-person figure

## Local Run

Start FastAPI from the repo root:

```bash
.venv/bin/uvicorn api.app:app --reload
```

Start the web app:

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3000`.

Development writes generated files to `.next-dev`; production builds use `.next`.
This lets `npm run build` run while the dev server stays open without breaking its CSS or JavaScript.

The web app calls its own `/api/predict` route, which forwards requests to FastAPI
using `API_BASE_URL` and optional `API_TOKEN`. This keeps production API credentials
out of browser JavaScript.

## Environment

```bash
API_BASE_URL=http://127.0.0.1:8000
API_TOKEN=
```

## Production Build

```bash
npm run typecheck
npm run build
```

## Content regression tests

With Node.js 22.18 or newer, run `npm test`. These tests cover the action list (which items
carry a published reduction and how it changes the 100-person figure) and the 3D figure's inputs.
