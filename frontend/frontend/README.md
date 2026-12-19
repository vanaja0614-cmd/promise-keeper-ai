# PromiseKeeper AI Frontend

## Overview

PromiseKeeper AI is a React and TypeScript frontend for managing customer complaints, commitments, verification outcomes, memory operations, and resolution intelligence. The current build includes synthetic demo data and localStorage persistence.

## Development

```bash
npm install
npm run dev
```

The Vite development server normally runs at `http://localhost:5173`.

## Production Build

```bash
npm run build
npm run preview
```

## Environment Variables

Copy `.env.example` to `.env`:

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_API_TIMEOUT_MS=10000
```

- `VITE_API_BASE_URL` is the public frontend URL for the separately deployed backend.
- `VITE_API_TIMEOUT_MS` controls the frontend request timeout.
- Never put Groq, Hindsight, database, bearer, or backend secret credentials in `VITE_*` variables.

## Demo Mode

The application uses clearly labelled synthetic records and localStorage by default. Demo reset is available in Settings. Live backend operations require verified backend endpoints and must not silently fall back to mock data.

## Backend Responsibilities

Authentication, Groq reasoning, Hindsight memory operations, database access, verification evidence, and sensitive business actions must remain in the backend. The frontend should consume backend APIs and display returned audit/status results only.

## Deployment

Deploy the frontend with the same Vite build output used for static hosting. Configure `VITE_API_BASE_URL` for the production backend before building. Configure backend CORS to allow the frontend origin only. Deploy backend credentials and database settings through secure server-side environment variables.

## Known Integration Limitation

The backend project and Hindsight/Groq credentials were not available during the current frontend build. These integrations remain deployment blockers, not confirmed completed features. AI and memory operations remain mock/demo functionality until verified backend routes are connected.
