# Feedback Insights frontend

A static React app. It calls the backend only under relative `/api/...` paths, so the same build works behind Vite's
dev proxy, the local gateway (A9) and CloudFront (later): one origin, the session cookie and no CORS.

| Part          | Choice                                                                                  |
| ------------- | --------------------------------------------------------------------------------------- |
| UI            | React 19, TypeScript (strict), Vite                                                     |
| data          | TanStack Query (server state), the URL (the list's filters), no global store            |
| routing       | React Router 8, library mode (`createBrowserRouter`)                                    |
| style         | Tailwind CSS v4 (the Vite plugin), design tokens in `src/index.css`, small UI parts     |
| API types     | generated from the backend's OpenAPI document (`openapi-typescript`)                    |
| tests         | Vitest, Testing Library, jsdom; the network is mocked by MSW, so the real client runs   |
| lint / format | ESLint (typescript-eslint strict, react-hooks, jsx-a11y-x), Prettier with Tailwind sort |

## Pages (A8a)

| Path            | What                                                                                      |
| --------------- | ----------------------------------------------------------------------------------------- |
| `/login`        | the login; after it, back to the page the user wanted                                     |
| `/password`     | changing one's own password; required (and the only page) while it is a temporary one     |
| `/feedback`     | the list: filters, free-text search, order, pages, the CSV export; all of it in the URL   |
| `/feedback/:id` | one item: the text, the AI's tags with their source and confidence, the history, the form |

The dashboard, the mismatch view, the digests, the import, the reprocessing and the users come in A8b.

## Structure

```text
src/
  api/        client.ts (fetch, CSRF, errors), types.ts, vocabulary.ts, schema.ts (generated)
  app/        the routes, the query client
  auth/       the session (the ["me"] query), the login, the password page, the route guard
  feedback/   the list, its filters (filters.ts: URL <-> filters <-> API query), the detail, the correction
  layout/     the header and navigation
  ui/         Button, Field, Select, Checkbox, Fieldset, Badge, Card, Alert, PageHeader, Loading
  test/       the MSW server, fixtures, renderApp(), the keyboard-only test
```

Pages use the `ui/` parts instead of repeating class lists. They are native elements (`button`, `select`, `input`,
`label`, `fieldset`, `details`) with a visible focus ring, so the whole app works with the keyboard.

## Run it

The backend must run on port 8080 (`docker compose up` in the repository root, see the main README):

```bash
npm ci
npm run dev        # http://localhost:5173; /api is proxied to http://127.0.0.1:8080
```

## Check it

```bash
npm run lint       # ESLint and Prettier
npm run typecheck  # tsc
npm test           # Vitest
npm run build      # tsc, then the production build in dist/
```

## The API types

`src/api/schema.ts` is generated; never edit it by hand. When the backend's routes or models change:

```bash
(cd ../api && uv run python -m feedback_insights.openapi_doc)   # rewrites apps/api/openapi.json
npm run gen:api                                                # rewrites src/api/schema.ts
```

A backend test fails when `openapi.json` is stale; the frontend CI job generates the types again and fails when they
differ from the committed file. `src/api/vocabulary.ts` holds the enum values as lists (the URL's filters are checked
against them); a type check fails the build when the backend adds a value the lists do not have.
