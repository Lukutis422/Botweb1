# Workspace

## Overview

pnpm workspace monorepo using TypeScript. Each package manages its own dependencies.

## Stack

- **Monorepo tool**: pnpm workspaces
- **Node.js version**: 24
- **Package manager**: pnpm
- **TypeScript version**: 5.9
- **API framework**: Express 5
- **Database**: PostgreSQL + Drizzle ORM
- **Validation**: Zod (`zod/v4`), `drizzle-zod`
- **API codegen**: Orval (from OpenAPI spec)
- **Build**: esbuild (CJS bundle)

## Key Commands

- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- `pnpm --filter @workspace/api-server run dev` — run API server locally

## WebCreator backend

Two endpoints implementing the Discord bot's `WebCreatorModal` flow, plus view + editor pages:

- `POST /api/generate` — body: prompt text. Calls Anthropic (`claude-sonnet-4-6`) with a website-generation system prompt and returns a single self-contained HTML document as `text/html`.
- `POST /api/upload` — body: HTML text. Stores the HTML in the `sites` table (Postgres via Drizzle) under a short random id and returns `{ id, url, edit }`.
- `GET /api/sites/:id` — serves the stored HTML at the public `url`.
- `GET /api/sites/:id/edit` — split-pane in-browser editor (left: HTML source, right: live preview iframe). Cmd/Ctrl+S saves.
- `PUT /api/sites/:id` — replaces the stored HTML.

The Anthropic SDK uses Replit AI Integrations env vars (`AI_INTEGRATIONS_ANTHROPIC_BASE_URL`, `AI_INTEGRATIONS_ANTHROPIC_API_KEY`) — auto-provisioned, no user API key.

See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.
