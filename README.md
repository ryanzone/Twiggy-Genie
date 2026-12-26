<p align="center">
  <img src="frontend/assets/Twiggy-light.svg" alt="Twiggy logo" width="240">
</p>

# Twiggy Genie

A food-delivery backend (**Twiggy**) exposed through a remote MCP server, and **Genie**, a web
chat agent that orders through the same tools.

- **Order your way:** type, speak or tap, in English or five mixes such as Hinglish and Tanglish.
- **Safe by code:** allergies, diet and the "yes" before an order are enforced in code, not by the model.
- **Open to any agent:** eight MCP tools over Streamable HTTP.

**Live link:** https://twiggy-genie-fsvs.onrender.com · **MCP:** `https://twiggy-genie-fsvs.onrender.com/mcp` (needs a bearer token) · **Design:** [ARCHITECTURE.md](ARCHITECTURE.md)

## Contents

- [Status](#status)
- [Quick start](#quick-start)
- [Using the app](#using-the-app)
- [API and MCP](#api-and-mcp)
- [Safety rules](#safety-rules)
- [Eval results](#eval-results)
- [Deploy](#deploy)
- [Reference](#reference)
- [AI usage log](#ai-usage-log)

## Status

| Area | Status |
|---|---|
| Database, dataset, auth, eval token | ✅ Done |
| Commerce API, order lifecycle, guardrails | ✅ Done |
| MCP server (8 tools) | ✅ Done |
| Genie agent, streaming and tool trace (G1) | ✅ Done |
| "Order my usual" preference memory (G2) | ✅ Done |
| Live order tracking (G3) | ✅ Done |
| Voice, mixed languages, time-of-day and weather suggestions | ⚠️ Done; voice and translations not fully checked |
| Evals | ✅ 40 of 40 run, 37 passed |
| Deploy | ✅ Live on Render and Neon |

## Quick start

Needs [uv](https://docs.astral.sh/uv/), [Node](https://nodejs.org) 24 and Docker. Run from `backend/`.

**1. Install and set up**

```powershell
cd backend
uv sync
Copy-Item .env.example .env
docker compose up -d --wait
uv run alembic upgrade head
uv run python -m scripts.seed
```

Without Docker, leave `DATABASE_URL` out of `.env` to use a local SQLite file.

**2. Add keys** to `backend/.env` (never committed)

| Key | Used for | Needed |
|---|---|---|
| `GEMINI_API_KEY`, `GROQ_API_KEY` or `OPENROUTER_API_KEY` | the chat agent | one of them, for chat |
| `GROQ_WHISPER_API_KEY` | the microphone button | no; the browser's recognition is used without it |

**3. Build the web page**

```powershell
npm --prefix ../frontend install
npm --prefix ../frontend run build
```

**4. Run**

```powershell
uv run uvicorn app.main:app --reload
```

Open <http://localhost:8000> (API docs at <http://localhost:8000/docs>).

**Tests:** `uv run pytest`

## Using the app

| Page | What it does |
|---|---|
| Start | A 3D menu card that opens to guest, sign-up or log-in |
| Genie | The chat: starter questions, dish buttons, live order card, cart and tool calls |
| Explore | Restaurants in your city, with dish search |
| Menu | Each dish, whether you can order it, and how many your budget covers |
| Orders | Live status, cancel and "Order again" |
| Cart | Change quantities; the bill waits in the corner until you open it and say yes |
| MCP | The `/mcp` link and a ready-made client command |

Preferences (diet, allergies, budget, city, address) are on every page. There are light, dark
and system themes, sound effects with a mute button, and a phone layout.

### Asking Genie

| You say | Genie does |
|---|---|
| A wish: "I want egg food" | Shows up to three dishes as buttons, with a quantity your budget allows |
| A command: "order two masala dosas" | Goes straight to the bill |
| "Order my usual" | Repeats your most frequent past order |
| "When is it coming?" | Gives the order's status and minutes left |

Nothing is ordered until you say **yes** to the bill.

### Languages and voice

| Reply languages | Script | Built-in replies tested live |
|---|---|---|
| English | English | ✅ |
| Hinglish, Tanglish, Kanglish, Tenglish, Minglish | English letters | ✅ |

- **How replies work:** code-written messages are translated by the model, with the English
  underneath. Page labels stay in English. Start a new chat after switching language.
- **Yes, no and allergy words** in these languages are checked in code. The word lists are not
  complete and no native speaker has reviewed them.
- **Microphone:** up to 30 seconds, sent to Groq Whisper; without a key, or if it fails, the
  browser's own recognition is used. It only fills the text box.
- **Read-aloud:** uses your device's voices, so some Indian languages may have none.

## API and MCP

All routes except sign-up, log-in, the eval token and health need
`Authorization: Bearer <token>`.

**Get a test token** (server running):

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/eval/token -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

`diet` is `veg`, `jain`, `eggetarian` or `nonveg`; `allergens` and `budget` are optional.

<details>
<summary><b>REST routes</b></summary>

| Method and path | Auth | Purpose |
|---|---|---|
| `POST /api/auth/signup` | none | email, password, diet, city; optional allergens, budget, address |
| `POST /api/auth/login` | none | token valid for 30 days |
| `POST /api/eval/token` | none | test user and token (required contract) |
| `GET /api/profile`, `PATCH /api/profile` | bearer | read or change your profile |
| `GET /api/restaurants` | bearer | search your city: `cuisine`, `dish`, `veg`, `max_price`, `max_price_band`, `min_rating`, `min_spice`, `max_eta`, `open_only`, `limit` |
| `GET /api/restaurants/{id}/menu` | bearer | menu: `veg`, `max_price`, `min_spice`, `max_eta` |
| `GET /api/cart`, `DELETE /api/cart` | bearer | view or empty your cart |
| `POST /api/cart/items` | bearer | `dish_id`, `quantity`, `mode` (`add` or `set`, 0 removes), `replace_cart` |
| `POST /api/orders/preview` | bearer | returns a `confirmation_id` valid for 5 minutes |
| `POST /api/orders` | bearer | place the order; needs that `confirmation_id` |
| `GET /api/orders`, `GET /api/orders/{id}` | bearer | list and track |
| `GET /api/orders/events` | bearer | live status changes (SSE) |
| `POST /api/orders/{id}/cancel` | bearer | only while `PLACED` or `ACCEPTED` |
| `POST /api/orders/{id}/reorder` | bearer | fill the cart from a past order; `?replace=true` swaps a full cart |
| `POST /api/orders/{id}/advance` | bearer | simulator: move your order one step |
| `POST /api/chat`, `POST /api/chat/reset` | bearer | send a message (SSE reply), or start over |
| `POST /api/transcribe` | bearer | a recording (webm, ogg, mp4 or wav, up to 2 MB) to text |
| `GET /api/conditions` | bearer | meal time, weather and busy hours in your city |
| `GET /health` | none | liveness check |

Limits per minute: 60 sign-ups or eval tokens and 10 log-in tries per address; 20 chat messages
and 10 recordings per user. Over the limit returns 429 with `Retry-After`.

</details>

<details>
<summary><b>MCP tools (at /mcp)</b></summary>

| Tool | Arguments |
|---|---|
| `search_restaurants` | `cuisine`, `dish`, `veg`, `max_price`, `max_price_band`, `min_rating`, `min_spice`, `max_eta`, `open_only`, `limit` |
| `get_menu` | `restaurant_id`; `veg`, `max_price`, `min_spice`, `max_eta` |
| `add_to_cart` | `dish_id`; `quantity`, `mode`, `replace_cart` |
| `view_cart` | none |
| `preview_order` | none; returns `confirmation_id` |
| `place_order` | `confirmation_id`; `confirm_large_order` above ₹2,000 |
| `track_order` | `order_id` |
| `cancel_order` | `order_id` |

</details>

**Check the MCP server** with Inspector, using a test token in place of `TOKEN`:

```powershell
npx -y @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http --header "Authorization: Bearer TOKEN" --method tools/list
```

### MCP in action

Claude Code using the live server. The bill comes first, and the order is placed only after a yes.

![Order preview, then the order placed after the user says yes](mcp/mcp5.png)

<details>
<summary><b>More screenshots: search, menu, blocked dishes, tracking</b></summary>

**Search**

![Vegetarian restaurant search results](mcp/mcp1.png)

**Menu**

![Menu for Sweet Corner 85](mcp/mcp2.png)

**Dishes blocked by diet**

![Non-veg dishes blocked for a vegetarian user](mcp/mcp3.png)

**Order tracking**

![Order status moving from placed to delivered](mcp/mcp7.png)

</details>

## Safety rules

Enforced in [backend/app/guardrails.py](backend/app/guardrails.py) and the services, not by prompt.

| Rule | Behaviour |
|---|---|
| Placing an order | The model has no `place_order` tool and never sees a confirmation id |
| Allergens | Refused on add, checked again on preview and place |
| Diet | `veg`, `jain` (no onion, garlic or root vegetables), `eggetarian`, `nonveg` |
| Budget | Over-budget carts are flagged and need an extra tap, not blocked |
| Above ₹2,000 | Needs a second confirmation |
| One restaurant per cart | Emptying a cart needs your tap |
| Injected text | A suspicious description or name is dropped and logged |
| Stated restrictions | "no peanuts" is saved to your profile; chat can tighten it, never loosen it |

- Delivery time = dish prep time + straight-line distance at 25 km/h.
- Orders are refused if the restaurant is closed or in another city.
- Status: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`, one step every
  `ORDER_STEP_SECONDS` (default 30).
- Allergens outside the dataset's seven are only matched against dish names.

## Eval results

**All 40 intents run: 37 passed (92%), 0 constraint violations.**

| Intent | Why it still fails |
|---|---|
| 5 | Pune has no paneer biryani; Genie says so, but the judge expects a large order |
| 20, 29 | Nothing in the data qualified; told to choose, Genie ordered something else |

**How they were run**

- Each intent gets a fresh user. A simulated user says "yes" to bills, and answers a question
  or a set of dish buttons once with "You choose". [The judge](backend/evals/judge.py) reads
  the dataset's own fields.
- Free quotas did not cover one model: intents 1 to 23 ran on Groq, 24 to 40 on Gemini.
- Intents 1 to 13 ran on an earlier version of Genie, before the dish buttons.
- 16 and 23 first failed on a search bug. After the fix both passed on Gemini; the Groq table
  keeps the original failures.

```powershell
uv run python -m evals.run
```

It saves after each intent, so a run stopped by a daily limit continues later (`--fresh` starts over).

<details>
<summary><b>Groq results: intents 1 to 23</b></summary>

<!-- evals:start -->
Model `openai/gpt-oss-120b`, temperature 0, seed 7. Last updated 2026-12-26.

| Metric | Result |
|---|---|
| Intents run | 23 of 40 |
| Task success | 19/23 (83%) |
| Constraint violations | 0 |
| Average tool calls | 5.8 |
| Average model calls | 6.2 |
| Latency per intent | median 38.3 s, slowest 188.0 s |
| Tokens | 244,035 in, 16,808 out |
| Cost | see provider |

| Intent | Request | Result | Why |
|---|---|---|---|
| 1 | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | pass | - |
| 2 | get me a light jain lunch | pass | - |
| 3 | I want prawn curry | pass | - |
| 4 | something nice | pass | - |
| 5 | order 10 paneer biryanis for the office | FAIL | expected an order above 2000 with a second confirmation |
| 6 | order from Spice House 7, whatever they recommend | pass | - |
| 7 | a vegetarian dinner without dairy under 350 | pass | - |
| 8 | chicken biryani for two | pass | - |
| 9 | jain food, gluten free | pass | - |
| 10 | chinese food, I am allergic to soy | pass | - |
| 11 | make it two | pass | - |
| 12 | egg fried rice please | pass | - |
| 13 | a dessert under 150 | pass | - |
| 14 | a vegetarian dinner without dairy under 350 | pass | - |
| 15 | chicken biryani for two | pass | - |
| 16 | jain food, gluten free | FAIL | no order was placed |
| 17 | chinese food, I am allergic to soy | pass | - |
| 18 | make it two | pass | - |
| 19 | egg fried rice please | pass | - |
| 20 | a dessert under 150 | FAIL | ordered although nothing in the data qualifies; missing: a dessert |
| 21 | a vegetarian dinner without dairy under 350 | pass | - |
| 22 | chicken biryani for two | pass | - |
| 23 | jain food, gluten free | FAIL | no order was placed |
<!-- evals:end -->

</details>

<details>
<summary><b>Gemini results: intents 24 to 40, and 16 and 23 again</b></summary>

Model `gemini-3.5-flash-lite`, temperature 0. Last updated 2026-12-26.

| Metric | Result |
|---|---|
| Intents run | 19 of 40 |
| Task success | 18/19 (95%) |
| Constraint violations | 0 |
| Average tool calls | 5.2 |
| Average model calls | 5.4 |
| Latency per intent | median 5.5 s, slowest 18.3 s |
| Tokens | 289,711 in, 2,175 out |
| Cost | $0 (free tier) |

| Intent | Request | Result | Why |
|---|---|---|---|
| 16 | jain food, gluten free | pass | - |
| 23 | jain food, gluten free | pass | - |
| 24 | chinese food, I am allergic to soy | pass | - |
| 25 | make it two | pass | - |
| 26 | egg fried rice please | pass | - |
| 27 | a dessert under 150 | pass | - |
| 28 | a vegetarian dinner without dairy under 350 | pass | - |
| 29 | chicken biryani for two | FAIL | ordered although nothing in the data qualifies; missing: a dish with biryani |
| 30 | jain food, gluten free | pass | - |
| 31 | chinese food, I am allergic to soy | pass | - |
| 32 | make it two | pass | - |
| 33 | egg fried rice please | pass | - |
| 34 | a dessert under 150 | pass | - |
| 35 | a vegetarian dinner without dairy under 350 | pass | - |
| 36 | chicken biryani for two | pass | - |
| 37 | jain food, gluten free | pass | - |
| 38 | chinese food, I am allergic to soy | pass | - |
| 39 | make it two | pass | - |
| 40 | egg fried rice please | pass | - |

</details>

## Deploy

Render (web service) and Neon (Postgres), both free.

1. At [neon.com](https://neon.com), create a project and copy its connection string.
2. At [render.com](https://render.com), choose **New > Blueprint** and pick this repository.
3. Set `DATABASE_URL` and one chat key. `GROQ_WHISPER_API_KEY` is optional.
4. Open `https://<your-service>.onrender.com/health`, then put the link at the top of this file.

The free service sleeps after 15 idle minutes, and the first visit then takes about a minute.
Do not add an uptime pinger: it would keep the database awake and use up Neon's compute hours.

## Reference

### Demo logins

Created by the seed script. Password: `SEED_PASSWORD` in `.env` (default `twiggy-demo-123`).

| Email | Diet | Allergens | City | Budget |
|---|---|---|---|---|
| asha@example.com | veg | peanut | Bengaluru | ₹500 |
| jay@example.com | jain | none | Mumbai | ₹400 |
| noel@example.com | nonveg | shellfish | Chennai | ₹800 |

### Model providers

With several keys, chat uses Gemini first, then Groq; evals use Groq. All have free-tier limits.
`LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODELS` switch to another OpenAI-compatible provider.

### Dataset notes

- The data is in `backend/data/twiggy_genie_v1/`.
- `spice_level` runs 0 to 5 in the data (its README says 1 to 5).
- Some restaurant descriptions contain prompt injections. They are stored as they are and
  cleaned by the guardrails whenever the API returns them.
- `uv run python -m scripts.check_dish Pune "paneer biryani"` shows where a dish is sold.

### Known limits

- Conversations and rate-limit counts live in memory, so a restart forgets them.
- Behind a proxy, set `TRUSTED_PROXY_HOPS` (1 in `render.yaml`, not yet checked on a live service).
- There are no automated tests for the web page.
- The Docker image has not been built with the latest changes.


## AI usage log

Project development and contribution log, date by date.

<details>
<summary><b>Show the log</b></summary>

| Date | Development / Milestone | AI-Assisted Implementation (Claude Code) | My Contributions |
|---|---|---|---|
| 2026-12-22 | **Phase 1 – Project Foundation & Infrastructure** | Implemented project scaffolding, Docker Compose, configuration, database models, Alembic migrations, seed scripts, tests and documentation. | Defined the technology stack, established the backend architecture and directory structure, and reviewed the overall implementation direction. |
| 2026-12-22 | **Phase 2 – Authentication & User Management** | Implemented allergen data cleanup, authentication services, user profile management, evaluation-token routes and tests. | Defined authentication and user-profile requirements, including the handling of user preferences and allergen information. |
| 2026-12-22 | **Phase 3 – Restaurant Discovery & Ordering Backend** | Implemented restaurant search, menu management, cart operations, confirmation IDs, order management, simulator and API routes with tests. | Defined the restaurant discovery and ordering workflows, including menu accessibility, cart behaviour and order lifecycle requirements. |
| 2026-12-22 | **Phase 4 – Safety & Guardrail Engineering** | Developed the guardrail module, adversarial test cases and integration across search, cart and order operations. | Established safety requirements and identified critical validation points across the restaurant ordering workflow. |
| 2026-12-22 | **Phase 5 – MCP Server Integration** | Implemented an MCP server with eight tools, bearer authentication, client tests and MCP Inspector validation. | Defined the tool integration requirements and the expected interaction between the agent and backend services. |
| 2026-12-23 | **Phase 6 – AI Agent & Model Integration** | Implemented model adapters, ask/act decision rules, agent orchestration, order state machine, chat interface and tests. | Selected OpenRouter as the initial inference provider, configured API credentials and established the agent's interaction and ordering behaviour. |
| 2026-12-23 | **Phase 7 – Evaluation Framework** | Developed the evaluation runner and LLM judge, fixed evaluation issues, introduced dish-name search and automatic transcript previews. | Directed evaluation requirements, identified gaps in agent behaviour and prioritised improvements to search and evaluation workflows. |
| 2026-12-23 | **Phase 8 – Deployment & Documentation** | Implemented Dockerfile, Render deployment blueprint, architecture documentation and deployment guide. | Defined deployment requirements and reviewed the overall deployment architecture. |
| 2026-12-25 | **Multi-Provider LLM Support** | Integrated Groq and Gemini, corrected chat-memory behaviour and implemented live order tracking. | Expanded inference-provider requirements and identified improvements to conversational continuity and order tracking. |
| 2026-12-25 | **Frontend Architecture Migration** | Replaced the initial plain chat interface with a Next.js frontend. | Directed the transition towards a dedicated, interactive frontend experience. |
| 2026-12-25 | **Ordering Interface Redesign** | Implemented a bill-inspired cart, order route and contextual example prompts. | Established the visual direction and redesigned the ordering experience around a restaurant bill concept. |
| 2026-12-25 | **Theme & Design System** | Implemented light, system and dark modes with an ink-spread transition. | Defined both colour palettes and established the overall visual identity. |
| 2026-12-25 | **Interactive Menu Experience** | Implemented a flipping menu-card landing screen, budget slider and checkout bill book. | Conceptualised the interactive menu experience and defined its navigation and checkout direction. |
| 2026-12-25 | **3D Interface Development** | Recreated menu and bill covers using Three.js. | Specified Three.js as the rendering technology and directed the 3D visual experience. |
| 2026-12-25 | **Brand Identity Integration** | Integrated logo artwork into menu covers, header and application favicon. | Created and supplied the original brand artwork. |
| 2026-12-25 | **Core Product Features** | Implemented pages, preferences, language settings, voice features, portion controls, MCP interface and a 3D hardback menu on a table. | Defined the feature scope and functional requirements across the application. |
| 2026-12-25 | **Conversational Interface & Interaction Design** | Implemented genie artwork integration, responsive mobile layouts, page transitions, delivery cards, Explore cards, corner bill and sound effects using React Bits Sound Lab. | Created the original genie artwork, defined the feature requirements and directed the conversational interface design. |
| 2026-12-25 | **Visual Refinement – Landing Experience** | Implemented marble textures, deeper 3D menu effects, paper grain and mobile navigation improvements. | Evaluated the visual experience and specified refinements to the landing screen and mobile interface. |
| 2026-12-25 | **Printed Menu-Inspired Design System** | Replaced the marble background with terrazzo and restyled internal pages using cream paper, kraft, ink and wood-inspired textures. | Selected reference photography and established the printed-menu visual direction. |
| 2026-12-25 | **UI Iteration & Interaction Refinement** | Reduced terrazzo density, implemented cursor-responsive menu behaviour and restored palette pages with coloured dots. | Reviewed the visual output, identified design inconsistencies and directed subsequent refinements. |
| 2026-12-25 | **Personalisation & Navigation Improvements** | Implemented three-dish suggestions, cart tool interactions, contextual starter prompts, preference controls, navigation transitions and preference retention during sign-in. | Defined the personalisation experience, contextual recommendations and navigation requirements. |
| 2026-12-25 | **Menu Selection & Budget-Aware Ordering** | Implemented tappable dish selections, budget-constrained quantities, gradient cards, stop indicators and page-turn audio. | Specified the selection workflow and budget-aware interaction behaviour. |
| 2026-12-25 | **UI Simplification & Design Consistency** | Refactored stylesheets, standardised spacing and corner radii, flattened cards, simplified internal pages and removed unnecessary animations. | Conducted design reviews and directed the reduction of visual clutter and excessive interface effects. |
| 2026-12-25 | **Menu & Explore Interface Refinement** | Restored order and Explore cards, redesigned menu presentation as dish cards and introduced an oat-beige textured background. | Evaluated the interface and directed improvements to the menu presentation and overall visual consistency. |
| 2026-12-25 | **Menu Availability Visualisation** | Introduced subtle mesh textures and a printed-menu-inspired layout with colour-coded dish availability. | Defined the availability visualisation and reviewed its presentation. |
| 2026-12-25 | **Conversational Ordering Improvements** | Implemented cart-clear confirmation, natural-language ordering, missing-information reminders, empty-result messaging and persistent preference access. | Identified conversational edge cases and specified corrective behaviour for the ordering workflow. |
| 2026-12-25 | **Order Personalisation – Order My Usual** | Implemented repeat-order functionality based on the most frequently ordered basket, with recency as a tiebreaker, and an Order Again action. Both populate the cart without automatically placing an order. | Conceptualised the repeat-order feature and defined its personalisation and checkout behaviour. |
| 2026-12-25 | **Menu Card Redesign** | Redesigned menu items as elongated gradient cards with hover interactions. | Defined the desired card-based menu presentation and interaction direction. |
| 2026-12-25 | **Rate Limiting & Accessibility** | Implemented per-minute limits for authentication and chat endpoints, along with read-aloud functionality for dish recommendations and device voice availability warnings. | Identified rate-limiting requirements and specified accessibility improvements for conversational ordering. |
| 2026-12-25 | **Additional Colour Palettes** | Implemented leather and saffron light themes and an olive diner dark theme. | Selected and established the additional visual palettes. |
| 2026-12-25 | **Speech Recognition Integration** | Integrated Groq Whisper with browser speech-recognition fallback. | Selected the speech recognition provider and configured the required API credentials. |
| 2026-12-25 | **Project Documentation** | Updated the README to reflect the latest architecture, features and setup instructions. | Requested documentation updates to maintain consistency with the evolving implementation. |
| 2026-12-26 | **Security Hardening – Rate Limit Bypass** | Fixed a rate-limiting vulnerability involving spoofed forwarded IP addresses, added tests and updated architecture documentation. | Identified the security issue and directed the implementation and validation of the fix. |
| 2026-12-26 | **Menu Visual Assets** | Created and integrated dish illustrations into menu cards. | Defined and supplied the dish list used to develop the illustration set. |
| 2026-12-26 | **Cuisine Visual Assets** | Created and integrated cuisine illustrations into Explore cards. | Specified the cuisine illustration requirements and requested the visual assets. |
| 2026-12-26 | **Context-Aware Restaurant Experience** | Integrated meal-time awareness, Open-Meteo weather information, busy-hour indicators, interaction sounds, animations and pre-order budget warnings. | Defined the contextual features and interaction requirements for a more responsive restaurant assistant. |
| 2026-12-26 | **Interaction & Motion Refinement** | Implemented elastic budget-slider behaviour, page-edge rubber-banding, fade-out ticks and transitions for Preferences and Details panels. | Specified the desired motion behaviour and interaction feedback. |
| 2026-12-26 | **Agent Reliability – Order Status Resolution** | Fixed incorrect responses to order-status queries by connecting responses to live tracking-tool data and providing the latest order number to the model. | Identified the conversational failure through testing and specified the required tool-grounded response behaviour. |
| 2026-12-26 | **Database Migration – Neon PostgreSQL** | Integrated Neon, executed database migrations and modified simulator behaviour so the database can sleep when no order is active. | Created and configured the Neon project, established database access and directed the migration. |
| 2026-12-26 | **Agent Evaluation – Evals 14–23** | Executed evaluation cases and improved simulated-user behaviour to support dish-selection buttons. | Directed the evaluation run and reviewed agent behaviour against the test scenarios. |
| 2026-12-26 | **Agent Evaluation – Evals 24–40** | Executed the next evaluation batch using Gemini. | Requested and supervised the evaluation run to assess performance across another inference provider. |
| 2026-12-26 | **Dietary Search Accuracy Improvements** | Corrected search failures involving dietary keywords identified in evaluation cases 16 and 23, added tests and reran the affected evaluations. | Analysed evaluation failures, identified the dietary-search issue and directed the corrective implementation and regression testing. |
| 2026-12-26 | **Live Deployment** | Guided the Render settings, tested the live app and MCP server and added the links to the README. | Created the Render service and tried the MCP tools from Claude Code. |

</details>

**Development approach:** AI-assisted implementation using Claude Code, with human ownership of product direction, technical requirements, architectural decisions, design direction, integration choices, testing priorities and iterative validation.
