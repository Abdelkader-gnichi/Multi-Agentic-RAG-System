# Vue.js Frontend Design Spec
**Date:** 2026-05-03
**Project:** Multi-Agent Agentic RAG System — Frontend Application
**Status:** Approved

---

## Context

The backend is a production-grade Multi-Agent Agentic RAG system (FastAPI + LangGraph) with 6 specialist agents (HR, Safety, Maintenance, Onboarding, Action, General), a 10-stage RAG pipeline, SSE streaming chat, JWT auth with 3 roles (employee/moderator/admin), KB document management, and 4 action tools (email, book-leave, schedule-meeting, report-failure). The frontend directory exists but is empty. This spec defines the complete Vue.js frontend for that system.

---

## 1. Tech Stack

| Layer | Choice |
|---|---|
| Framework | Vue 3.5 (Composition API, `<script setup>`, TypeScript strict) |
| Build | Vite 6 |
| State | Pinia 2 |
| Router | Vue Router 4 |
| Styling | TailwindCSS v3 (`darkMode: 'class'`) |
| Components | shadcn-vue (Radix Vue primitives) |
| HTTP | Axios with interceptors (token refresh, retry, RFC 7807 error normalization) |
| SSE | Native `EventSource` wrapped in `useChat.ts` composable |
| Utilities | @vueuse/core (breakpoints, storage, textarea autosize, color mode) |
| Markdown | markdown-it with sanitization |
| Virtual scroll | @tanstack/vue-virtual (conversation list, document list) |
| Icons | lucide-vue-next (tree-shaken SVG) |
| Fonts | @fontsource/inter + @fontsource/jetbrains-mono (no external requests) |

---

## 2. Project Structure

```
frontend/
├── src/
│   ├── assets/
│   │   └── colors.ts                ← SINGLE SOURCE OF TRUTH for all colors
│   ├── components/
│   │   ├── ui/                      ← shadcn-vue primitives (Button, Input, Badge, Dialog…)
│   │   ├── chat/
│   │   │   ├── ChatMessage.vue      ← message bubble (user + assistant variants)
│   │   │   ├── StreamBubble.vue     ← streaming assistant message with cursor
│   │   │   ├── CitationCard.vue     ← expandable citation list below answer
│   │   │   └── StreamCursor.vue     ← blinking teal ▋ cursor
│   │   ├── agent/
│   │   │   ├── PipelinePanel.vue    ← right-side agent activity panel
│   │   │   ├── StageRow.vue         ← single pipeline stage (pending/active/done/failed)
│   │   │   ├── RetrievalDetails.vue ← chunk counts, expandable drawer
│   │   │   └── ReflectionLog.vue    ← self-reflection iterations timeline
│   │   ├── kb/
│   │   │   ├── DocumentCard.vue     ← document list item with actions
│   │   │   ├── UploadZone.vue       ← drag-and-drop upload area
│   │   │   └── IngestionProgress.vue← polling job status tracker
│   │   ├── actions/
│   │   │   ├── ActionHistoryTable.vue
│   │   │   ├── EmailForm.vue
│   │   │   ├── LeaveForm.vue
│   │   │   ├── MeetingForm.vue
│   │   │   └── FailureReportForm.vue
│   │   └── layout/
│   │       ├── AppSidebar.vue       ← persistent left sidebar
│   │       ├── ThreeColumnLayout.vue← shell: sidebar + chat + agent panel
│   │       ├── ThemeToggle.vue      ← sun/moon icon button
│   │       └── SystemHealthDot.vue  ← sidebar footer health indicator
│   ├── composables/
│   │   ├── useChat.ts               ← EventSource lifecycle, SSE event → store mutations
│   │   ├── useRetry.ts              ← exponential backoff (1s→2s→4s, max 3, 5xx only)
│   │   ├── useAuth.ts               ← token management, auto-refresh on 401
│   │   └── useKnowledgeBase.ts      ← document CRUD, ingestion polling
│   ├── stores/
│   │   ├── auth.ts                  ← user, access token (memory), refresh token (sessionStorage)
│   │   ├── chat.ts                  ← sessions map, messages per session, stream state
│   │   ├── agent.ts                 ← pipeline stages array, active domain, confidence, reflection log
│   │   ├── kb.ts                    ← documents list, active ingestion jobs
│   │   └── ui.ts                    ← theme, sidebar open, agent panel open, active toasts
│   ├── api/
│   │   ├── client.ts                ← Axios instance: base URL, interceptors, RFC 7807 normalization
│   │   ├── auth.ts                  ← register, login, refresh, me
│   │   ├── chat.ts                  ← POST /chat (SSE), GET/DELETE /conversations/:id
│   │   ├── kb.ts                    ← POST /kb/ingest, GET /kb/documents, DELETE /kb/documents/:id, GET /kb/status/:jobId
│   │   └── actions.ts               ← POST /actions/email|book-off|schedule-meeting|report-failure, GET /actions/history
│   ├── router/
│   │   └── index.ts                 ← routes + beforeEach role guard
│   ├── types/
│   │   └── index.ts                 ← TypeScript interfaces mirroring all backend schemas exactly
│   ├── styles/
│   │   └── globals.css              ← Tailwind base/components/utilities + CSS custom properties
│   └── pages/
│       ├── LoginPage.vue
│       ├── ChatPage.vue             ← default view; opens active session or empty state
│       ├── KnowledgeBasePage.vue    ← moderator/admin only
│       ├── ActionHistoryPage.vue
│       └── SettingsPage.vue
├── tailwind.config.ts               ← extends theme with colors from src/assets/colors.ts
├── vite.config.ts
├── tsconfig.json
└── index.html
```

---

## 3. Color Palette — `src/assets/colors.ts`

```typescript
export const colors = {
  bg: {
    base:    '#080D1A',   // deepest background
    surface: '#0F1629',   // cards, sidebar
    raised:  '#162038',   // hover states, dropdowns
    border:  '#1E2D4A',   // dividers, input borders
  },
  accent: {
    DEFAULT: '#00D4AA',
    bright:  '#06EFC2',   // hover/focus
    dim:     '#00A884',   // pressed
    muted:   '#00D4AA1A', // ghost backgrounds
  },
  text: {
    primary:   '#F1F5F9',
    secondary: '#94A3B8',
    muted:     '#4A5A7A',
    inverse:   '#080D1A',
  },
  domain: {
    hr:          '#818CF8',
    safety:      '#F87171',
    maintenance: '#FB923C',
    onboarding:  '#34D399',
    action:      '#A78BFA',
    general:     '#60A5FA',
  },
  status: {
    success: '#10B981',
    warning: '#F59E0B',
    error:   '#EF4444',
    info:    '#38BDF8',
  },
  light: {
    bg: {
      base:    '#F8FAFC',
      surface: '#FFFFFF',
      raised:  '#F1F5F9',
      border:  '#E2E8F0',
    },
    text: {
      primary:   '#0F172A',
      secondary: '#475569',
      muted:     '#94A3B8',
    },
  },
} as const
```

**Rule:** Zero hardcoded hex values in any `.vue` file or CSS. All Tailwind utility classes reference extensions defined in `tailwind.config.ts` that import from this file.

---

## 4. Routing

```
/login                 → public; redirects to /chat if already authenticated
/                      → redirect to /chat
/chat                  → all authenticated roles
/chat/:sessionId       → all authenticated roles
/knowledge-base        → moderator + admin only; /chat redirect with toast if employee
/actions/history       → all authenticated roles
/settings              → all authenticated roles
```

Route guard (`beforeEach`):
1. If unauthenticated and route is not `/login` → redirect `/login`
2. If authenticated and route is `/login` → redirect `/chat`
3. If `knowledge-base` and role is `employee` → redirect `/chat` + toast "You don't have access to the Knowledge Base"

---

## 5. Layout

### Three-Column Shell

```
[Sidebar 260px] | [Chat flex-1] | [Agent Panel 360px, slides in]
```

| Breakpoint | Sidebar | Agent Panel |
|---|---|---|
| < 768px | Off-canvas drawer (hamburger trigger) | Bottom sheet (pull-up during active query) |
| 768–1279px | Collapsible icon-rail (48px) | Expandable tab inside chat area |
| ≥ 1280px | Fully visible 260px | Fully visible 360px |

### Sidebar (top → bottom)
1. Logo + dark/light theme toggle
2. `+ New Chat` primary CTA
3. Nav items: Chat (all) · Action History (all) · Knowledge Base (moderator+ only) · Settings (all)
4. Conversation list grouped by date (Today / Yesterday / Last 7 Days) with virtual scrolling
5. Footer: user avatar + name + role badge + department + system health dot

### Conversation List Items
- Domain color dot + truncated first message (40 chars) + relative timestamp
- Active session: teal left-border highlight
- Hover: `bg.raised` background

---

## 6. Chat Feature

### SSE Event → UI Mapping

| Event | Action |
|---|---|
| `session_id` | Store session ID, update URL to `/chat/:sessionId` |
| `status` (stage) | Activate pipeline stage in agent store |
| `token` | Append to streaming bubble (batched via `requestAnimationFrame`) |
| `metadata` | Attach citations + confidence + cache_hit to message |
| `done` | Finalize bubble, hide cursor |
| `error` | Show error state bubble + retry button |

### Message Anatomy
- **User bubble**: right-aligned, `bg.raised` background
- **Assistant bubble**: left-aligned, domain-color left border, confidence badge, streaming cursor
- **Citations**: collapsible card below answer; inline `[1]` hover highlights matching card
- **Cache hit**: `⚡ From cache` chip replaces confidence badge; pipeline panel shows single-row summary
- **Action buttons**: regenerate, copy, thumbs up/down

### Input Bar
- Auto-resize textarea (1–6 lines), `@vueuse/core` `useTextareaAutosize`
- `Enter` sends · `Shift+Enter` newline
- Quick actions popover: 4 shortcuts pre-filling natural language prompts
- Send button disabled + spinner during active stream
- Character counter at 3500+ chars

### Error Handling

| Scenario | Behaviour |
|---|---|
| Network drop mid-stream | Partial message + "Connection lost — [Retry]"; exponential backoff reconnect (1s/2s/4s, max 3) |
| 429 rate limit | Toast with countdown |
| 500 server error | Error bubble with friendly message, question preserved |
| 401 mid-session | Silent token refresh + query retry |
| Empty answer | Friendly "couldn't find a good answer — try rephrasing" message |

---

## 7. Agent Transparency Panel

### Pipeline Stages (in order)

1. Cache Lookup
2. Intent Classification
3. Query Enhancement
4. Hybrid Retrieval
5. Fusion (RRF)
6. Re-ranking
7. Context Optimization
8. Generation
9. Self-Reflection
10. Citation Building

### Stage Row States

| State | Icon | Color | Animation |
|---|---|---|---|
| Pending | ○ | `text.muted` | None |
| Active | ⟳ | `accent.DEFAULT` | Spin + teal glow pulse |
| Completed | ✓ | `status.success` | Brief scale-up pop |
| Failed/fallback | ⚠ | `status.warning` | Static amber |

Each completed stage shows latency (ms) right-aligned. Progress bar fills based on pessimistic estimated duration.

### Retrieval Details (expandable on retrieval complete)
- Dense chunk count + mini bar
- BM25 chunk count
- Post-fusion total
- Post-reranking top-k
- Final context count
- Each number clickable → drawer with full chunk text, document title, relevance score, keyword tags

### Self-Reflection Log
- Compact timeline per iteration
- Shows score, safety-weighted flag, LLM feedback (truncated 80 chars, expandable)
- Passing iteration: green checkmark

### Cache Hit State
Collapses entire panel to single row: `⚡ Answered from semantic cache <1ms · Similarity: 0.97 · Saved ~2.4s`

### Visibility Rules
- Hidden at idle; slides in from right (200ms) when first SSE event arrives
- Stays visible after completion; user can collapse (persisted in `ui` store)
- Mobile: bottom sheet during active query

---

## 8. Knowledge Base Management (moderator/admin)

### Document List
- Filter panel: department (multi-select), file type, status (active/inactive)
- Virtual-scrolled list of `DocumentCard` components
- Each card: file icon, title, department badge, size, chunk count, version, upload date, status chip, `⋮` menu

### Upload Flow
1. `+ Upload Document` → modal with drag-and-drop zone
2. Optional title + department selection
3. On submit: transitions in-place to `IngestionProgress` tracker
4. Polls `GET /kb/status/:jobId` every 3s via `useKnowledgeBase.ts`
5. Shows 6 pipeline stages: uploaded → extracted → chunking (with progress bar) → enrichment → embedding → indexing
6. On failure: `error_message` from API + `[Retry Upload]` button

### Duplicate Detection
If hash matches: "This document already exists — [View existing] [Upload anyway as new version]"

### Document Actions (`⋮` menu)
- View chunks → side drawer (chunk text, token count, keyword tags)
- Re-ingest → inline progress
- Delete → confirmation dialog with chunk count warning → soft-delete

---

## 9. Action History & Quick Action Forms

### Action History Table
Columns: type icon, status badge, summary, date. Expandable row: subject/details, reference ID, latency, session link.

### Quick Action Forms (opened from chat input bar)
All 4 forms (Email, Leave, Meeting, Failure Report) share:
- Pre-filled context from current conversation (machine IDs, dates extracted)
- Confirmation step before submission
- Success: green toast with reference ID
- Failure: inline error + retry

### Settings Page
- Profile: display name (editable), department (read-only), role badge, change password
- Preferences: theme, agent panel default, notification sounds

---

## 10. Error Handling & Performance

### Global Error Handling
- Toast system: top-right, max 3 stacked, 5s auto-dismiss
- Page-level errors: friendly message + [Retry] + [Go home]
- `useRetry`: 3 attempts, 1s/2s/4s backoff, 5xx only

### Performance
| Technique | Detail |
|---|---|
| Code splitting | All pages lazy-loaded |
| Virtual scroll | Conversation list + document list via `@tanstack/vue-virtual` |
| SSE batching | Tokens buffered via `requestAnimationFrame` (prevents DOM thrashing) |
| Skeleton loaders | All async content — no spinners, no layout shift |
| API caching | Pinia stores cache responses; invalidated on mutation |
| Tailwind purge | Target <15KB CSS in production |
| Debounce | 300ms on search/filter inputs |

### Accessibility (WCAG 2.1 AA)
- All text/bg contrast ≥4.5:1 (teal on navy: 5.2:1)
- Full keyboard navigation, `focus-visible` only focus rings
- `aria-live="polite"` on streaming message container
- All form inputs have explicit `<label>` + `aria-describedby` for errors
- `prefers-reduced-motion` respected — all transitions disabled if set
- Minimum 44×44px touch targets on mobile
- Domain colors always paired with text label (never color-only meaning)
- `is_urgent=true`: pulsing red dot **and** `[URGENT]` text label

### System Health (sidebar footer)
- Polls `GET /health` every 30s
- Green/amber/red dot with tooltip showing postgres/elasticsearch/redis status

---

## 11. Backend Integration Reference

| Feature | Endpoint |
|---|---|
| Login | `POST /api/v1/auth/login` |
| Register | `POST /api/v1/auth/register` |
| Token refresh | `POST /api/v1/auth/refresh` |
| Current user | `GET /api/v1/auth/me` |
| Chat (SSE stream) | `POST /api/v1/chat` (`stream: true`) |
| Conversation history | `GET /api/v1/chat/conversations/:sessionId` |
| Delete conversation | `DELETE /api/v1/chat/conversations/:sessionId` |
| List documents | `GET /api/v1/kb/documents` |
| Upload document | `POST /api/v1/kb/ingest` (multipart) |
| Ingestion status | `GET /api/v1/kb/status/:jobId` |
| Delete document | `DELETE /api/v1/kb/documents/:documentId` |
| Send email | `POST /api/v1/actions/email` |
| Book leave | `POST /api/v1/actions/book-off` |
| Schedule meeting | `POST /api/v1/actions/schedule-meeting` |
| Report failure | `POST /api/v1/actions/report-failure` |
| Action history | `GET /api/v1/actions/history` |
| Health check | `GET /api/v1/health` |

Backend runs on `http://localhost:8000`. CORS allows `http://localhost:3000` (Vite dev server default port).

---

## 12. Verification Plan

1. `npm run dev` — app loads on localhost:3000, dark mode active by default
2. Login with employee credentials → `/chat` loads, sidebar shows correct nav (no Knowledge Base)
3. Login with moderator credentials → Knowledge Base nav item visible
4. Submit a chat query → SSE streams tokens, agent panel slides in, all 10 pipeline stages animate
5. Cache hit query → panel collapses to single-row cache summary
6. Safety domain query with `is_urgent=true` → red pulsing dot + `[URGENT]` label visible
7. Moderator: upload a PDF → ingestion progress tracker polls to completion
8. Moderator: delete a document → confirmation dialog, soft-delete confirmed
9. Quick action: book leave → form pre-fills, confirmation step, success toast with ref ID
10. Resize to 375px width → sidebar collapses to hamburger, agent panel becomes bottom sheet
11. Toggle light mode → all surfaces flip to light palette, no hardcoded color leaks
12. `npm run build` → bundle audit, CSS <15KB, no unused chunks
