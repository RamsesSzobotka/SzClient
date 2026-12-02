---
name: szclient-ui-ux
description: Visual and interaction rules for the SzClient desktop app (dark mint theme, three-column shell, context panel sections, inline command approval, settings dialog). Trigger: load before creating or changing any component, layout, style, color or interaction in frontend/.
license: Apache-2.0
metadata:
  author: szclient
  version: "1.0"
---

# SzClient UI/UX

Brand: **SzAI**, glyph `✦`. Spanish UI. Dark theme only. One mint accent. Desktop app.

Project spec and target mockups: `frontend/docs/ui-spec.md`. This skill is the rule set; the doc is
the reference to build against.

**Principle:** flat surfaces separated by 1px translucent borders, a single mint accent,
medium-high density, hierarchy through size and weight, never through extra colors.

## Tokens

Single source: `assets/tokens.css`, copied to `frontend/src/index.css`. Tailwind maps its theme to
these variables (`--color-surface: var(--surface)`). Never hardcode a hex value in a component.

| Group | Tokens |
|---|---|
| Surfaces | `--bg`, `--surface`, `--surface-raised`, `--surface-hover` |
| Line and text | `--line`, `--text`, `--muted` |
| Accent | `--accent`, `--accent-strong` |
| Semantic | `--user`, `--danger`, `--warn`, `--warn-2` |
| Spacing | `--gap` 16px, `--gap-s` 8px, `--pad-panel` 18px |
| Radius | `--radio` 6px, `--radio-s` 4px, `--radio-bubble` 14px, `--radio-composer` 8px, `--radio-modal` 10px |
| Measure | `--ancho-lectura` 760px, `--panel-contexto` 264px, `--ancho-composer` 900px |

Auxiliary colors (diffs, code, thinking, placeholder, scrollbar, toast error) are in the token
file. Use the token name, not the literal.

## Typography

| Role | Font | Size / weight |
|---|---|---|
| Base | `"Segoe UI Variable", "Aptos", system-ui` | 16px, 400 |
| Brand `h1` | Georgia, serif | 22px, `-.02em` |
| Empty state `h2` | Georgia, serif | `clamp(24px, 3vw, 32px)`, 500 |
| Dialog title | Georgia, serif | 24px, 500 |
| Section label | sans | 10px, 700, uppercase, `.12em` |
| Chat title | sans | 13px, `--muted` |
| Controls | sans | 12px, 400–650 |
| Message meta | sans | 11px |
| Code | `var(--mono)` | `.9em` |

Assistant body: `line-height: 1.62`, max width `--ancho-lectura`. User bubble: `1.55`.

## Layout — desktop only

Window minimum **1024×700**. No mobile layouts, no touch adaptations, no drawer patterns.

```
┌──────────┬────────────────────────────┬──────────────┐
│ sidebar  │ chat        header          │ context      │
│ 250–284  │            messages         │ 264px        │
│          │            composer         │ (collapsible)│
└──────────┴────────────────────────────┴──────────────┘
```

- Grid: `minmax(250px, 284px) 1fr 264px`, `height: 100vh`.
- Sidebar collapsed: `68px`. Context hidden: `0px`. Both variants combine.
- Only the message list scrolls (`flex: 1, min-height: 0, overflow-y: auto`); the composer never
  leaves the viewport.
- A chat session may have a project attached. New chat starts without one; the project selector
  belongs to that conversation. The context panel appears in `/chat`.
- One adaptation only: under 1180px the project selector narrows to 220px and the Context button
  drops its label. Below 1024 the layout is not supported.

## Shell ownership

`AppShell` owns the sidebar, the header and the context toggle. The header shows the page title on
the left, the current conversation's project selector in the center and the Context button on the
right. Pages never re-implement them.

## Components

### Sidebar
Brand `✦` in `--accent`. Collapse button top-right (28px, 4px radius). "Nuevo chat" full width,
40px, 6px radius, mint tint `rgba(141,225,208,.08)`, border `.32`, text `--accent`, weight 650.
The chat history sits below "Nuevo chat", fills the remaining sidebar height and scrolls
independently. Chat items are 38px, 4px radius, `--muted` 13px with a 6px dot; active:
`--surface-raised` + filled dot with mint glow. Settings button pinned at the bottom. There are no
separate Chat, Workspaces, Agents or Models navigation items.

### Header
`1fr auto 1fr`, 56px, bottom border. Centered project selector for the current conversation:
segmented rectangle, 6px radius, two buttons split by a 1px border. A new chat shows "Sin proyecto".
Context button 36px, 4px radius, `--surface-raised`;
`aria-expanded="true"` paints it `--accent`.

### Messages
Assistant: no box, text directly on `--bg` in `#dce5e8`, avatar 30px with `✦` and mint translucent
background. User: `row-reverse`, bubble right, max 560px, 14px radius, `--user` background.
Meta 11px `--muted`. Copy action 30px, hidden until hover/focus of the message.

**Markdown is mandatory.** Every assistant message renders Markdown: headings, bold, italic,
strikethrough, ordered/unordered lists, links, quotes, rules, tables, inline code and fenced code
blocks. Use `react-markdown` + `remark-gfm`; raw HTML stays disabled (no `dangerouslySetInnerHTML`),
links open in the system browser with `rel="noopener noreferrer"`, code is displayed and never
executed. Styles: `pre` on `--pre-bg` with horizontal scroll, inline `code` on `--code-bg`,
`blockquote` with a 3px `--accent-strong` left border, tables with `--line` borders.

**Pensando (thinking).** A row at the top of the assistant bubble: label **Pensando** on the left,
`▶` on the right. The whole row is the toggle button.

- Collapsed: `Pensando ▶`, 12px `--muted`.
- Click: arrow becomes `▼` and a box opens **inside the bubble** with the model reasoning.
- Click again: it closes and the arrow returns to `▶`. Two-state toggle.
- That box is technical: mono 12px, `--thinking-bg`, `--line` border, 4px radius, max 15em with its
  own scroll.
- While the model thinks and no text exists yet: three animated chat bubbles inside the bubble,
  staggered. Never loose dots or a spinner.
- `aria-expanded` on the row, `aria-controls` to the box.

### Composer
Max 900px, 8px radius, `--surface`, shadow `0 14px 35px rgba(0,0,0,.2)`. Focus-within: mint border
`rgba(141,225,208,.48)` plus a soft ring. Two rows in one box:

```
┌──────────────────────────────────────────────┐
│ Escribe tu mensaje…                          │
├──────────────────────────────────────────────┤
│ Luna-Latest ▼                    23k (8%) [➤]│
└──────────────────────────────────────────────┘
```

- Top row: borderless textarea, 52–200px, placeholder `#687482`.
- Bottom row: model selector left, context usage right, send button last.
- Model selector: **no box, no border, no background** — text 12px plus a 14px chevron. Hover raises
  the text to `--text`; focus ring. Menu on `--surface-raised`, 4px radius, 32px items.
- Context usage: mono 11px, pattern `23k (8%)` (low `--accent-strong`, medium `--warn`, high
  `--danger`).
- Send button 36×36, 4px radius, mint; becomes stop while running.
- No pill-shaped controls anywhere. Wide rounding is reserved for chat bubbles.

### Context panel
264px, left border, independent scroll, sections in fixed order:

1. **Proyecto** — name, path, state.
2. **Archivos cambiados** — cards with file name and `+n −n`; click opens `DiffDialog`.
3. **MCP / Herramientas** — list with 6px dots; enabled in `--accent-strong`.
4. **Subagentes** — executions: agent name, status, duration.

Section titles 13px uppercase. Cards on `--bg` with `--line` border, 4px radius. Adding a section
means adding one entry to the array, not new markup. Empty section shows a short Spanish message,
never a blank gap.

### ApprovalCard — not a dialog
Command approval for `execute_command` renders **above the composer**, same 900px width, no
backdrop, does not block the screen. `--surface-raised`, `--line` border, 6px radius.

- Command in mono, wrapped, selectable.
- Working directory in mono 11px `--muted`.
- Note: approval applies to this exact command only.
- **Aprobar** primary mint button, **Denegar** ghost with `--danger` hover.
- Disappears when resolved; the toast confirms the outcome.

### SettingsDialog
Native `<dialog>`, fixed size **760×560**, 10px radius, backdrop `rgba(3,6,9,.75)` with blur.
Two panes inside:

```
┌──────────────┬─────────────────────────────┐
│ General      │  Tema                       │
│ Agentes      │  Gestión de agentes        │
│ Modelos      │  Proveedores                │
│ MCP          │                             │
└──────────────┴─────────────────────────────┘
```

- Left nav 178px lists section names; active item mint tint `rgba(141,225,208,.09)`.
- Right pane shows the configurables for the selected section, with its own scroll.
- Sections are data, not markup: `General` (tema oscuro e idioma, fijos), `Agentes` (administración),
  `Modelos y proveedores` (Ollama local, cloud, credenciales guardadas en el backend), `MCP`
  (servidores y estado).
- Model selection belongs to the chat composer below the input, not a standalone screen or settings
  section.
- A new section is a new array entry; no layout change.
- `Esc` closes, focus is trapped and returned.

### DiffDialog
480px dialog, 10px radius: file name header, unified diff in mono 10.5px, `+` lines `--diff-add`,
`-` lines `--diff-del`, context `--diff-ctx`, headers `--diff-head`.

### Toasts, menu, banner
Toast fixed bottom-right, `--surface-raised`, 6px radius, error variant `#4b252b` / `#ffd9d9`.
Context menu 140px min, 6px radius, 32px items with 4px radius, hover `--surface-hover`. Warning
banner uses the warn tokens, never red.

## Motion

- New message and empty state: `aparece` (opacity + 8px rise), .28s / .45s.
- Hover: background, border and color .2s. Pensando arrow .15s. Context panel .18s.
- Loading: three chat bubbles with `burbuja` (3px rise + opacity), .15s and .3s delays. No loose
  dots, no spinners, no skeletons.

## Icons

Inline SVG, `viewBox="0 0 24 24"`, `fill="none"`, `stroke="currentColor"`, `stroke-width` 2
(1.8 for context icons), round caps, `aria-hidden="true"`. Lucide/Feather style. No icon fonts,
no emojis except the brand `✦`.

## Accessibility

- Icon-only buttons: `aria-label` + `title`.
- `aria-expanded` for disclosure, `role="status"` / `aria-live` for dynamic messages.
- Visible mint focus on every control; `outline: none` only with a border replacement.
- Keyboard: `Esc` closes dialogs, `Enter` sends, `Shift+Enter` newline.
- `[hidden] { display: none !important; }`.

## Do not

- Add a light theme, a second accent or decorative gradients.
- Copy mobile breakpoints or hover-less fallbacks from the original CSS.
- Put Spanish ids in code: identifiers in English, visible copy in Spanish.
- Build a modal for command approval — it is an inline card.
- Redesign tokens per component; change the token file once.
- Use pill-shaped buttons, chips or dropdowns. Wide rounding belongs to chat bubbles only.
- Render assistant text as plain text: Markdown is required.
