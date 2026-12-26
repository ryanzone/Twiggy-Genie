# Twiggy Genie

A food-delivery backend (**Twiggy**) exposed through a remote MCP server, and **Genie**, a web
chat agent that orders through the same tools.

- **Order your way:** type, speak or tap, in English or ten other Indian languages and mixes.
- **Safe by code:** allergies, diet and the "yes" before an order are enforced in code, not by the model.
- **Open to any agent:** eight MCP tools over Streamable HTTP.

**Live link:** not deployed yet · **Design:** [ARCHITECTURE.md](ARCHITECTURE.md)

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
| Deploy | ⏳ Files ready, not deployed |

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

- **Reply languages:** English, Hinglish, Tanglish, Kanglish, Tenglish, Minglish, Hindi, Kannada,
  Marathi, Tamil and Telugu. Code-written messages are translated by the model with the English
  underneath. Page labels stay in English.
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

Who did what, date by date.

<details>
<summary><b>Show the log</b></summary>

| Date | What | AI (Claude Code) | Me |
|---|---|---|---|
| 2026-12-22 | Phase 1: project setup, `docker-compose.yml`, config, database models, Alembic migration (autogenerated), import and seed scripts, tests, this README | Wrote all of it | Chose the stack and the `backend/` layout; review pending |
| 2026-12-22 | Phase 2: allergen clean-up, auth service, profile and eval-token routes, tests | Wrote all of it | Review pending |
| 2026-12-22 | Phase 3: search, menus, cart, confirmation ids, orders, simulator, routes, tests | Wrote all of it | Review pending |
| 2026-12-22 | Phase 4: guardrail module, trap tests, wiring into search, cart and orders | Wrote all of it | Review pending |
| 2026-12-22 | Phase 5: MCP server with 8 tools, bearer auth, client tests, Inspector check | Wrote all of it | Review pending |
| 2026-12-23 | Phase 6: model adapter, ask/act rules, agent with order state machine, chat page, tests | Wrote all of it | Chose OpenRouter and supplied the key; review pending |
| 2026-12-23 | Phase 7: eval runner and judge; fixed a judge bug, added dish-name search and an automatic preview after reading transcripts | Wrote all of it | Review pending |
| 2026-12-23 | Phase 8: Dockerfile, Render blueprint, ARCHITECTURE.md, deploy guide | Wrote all of it | Review pending |
| 2026-12-25 | Groq and Gemini support, chat memory fix, live order tracking | Wrote all of it | Review pending |
| 2026-12-25 | Next.js frontend replacing the plain page | Wrote all of it | Review pending |
| 2026-12-25 | Page redesign: bill-style cart, order route, example prompts | Wrote all of it | Chose the direction |
| 2026-12-25 | Light/system/dark switch with ink-spread transition | Wrote all of it | Chose both palettes |
| 2026-12-25 | Flipping menu-card start screen, budget slider, checkout bill book | Wrote all of it | Idea and direction |
| 2026-12-25 | Menu and bill covers redrawn in three.js | Wrote all of it | Asked for three.js |
| 2026-12-25 | Logo artwork on the covers, header and tab icon | Wired it in | Provided the artwork (`frontend/assets/`) |
| 2026-12-25 | Pages, preferences, languages, voice, portions, MCP page, 3D hardback menu on a table | Wrote all of it | Wrote the feature list |
| 2026-12-25 | Genie artwork in chat, phone layout, page transitions, delivery card, corner bill, Explore cards, sound effects (engine and sounds from [React Bits Sound Lab](https://reactbits.dev/tools/sound-lab), in `frontend/app/components/sounds/`) | Wrote the app code | Drew the genie and gave the feature list |
| 2026-12-25 | Marble start screen, deeper 3D menu, paper grain, top navbar on phones, rounded drop-downs | Wrote the code | Gave the feature list |
| 2026-12-25 | Terrazzo start screen (replaces marble); inside pages restyled after printed menus (cream paper, kraft, ink, wood) | Wrote the code and textures | Chose the reference photos |
| 2026-12-25 | Fewer terrazzo dots, menu follows the cursor, palette pages restored with coloured dots (printed-menu look removed) | Wrote the code | Reviewed and asked for changes |
| 2026-12-25 | Three-dish suggestions (code blocks cart tools), starter questions from preferences and time of day with shuffle, Preferences by the text box, icon buttons, sliding nav and list transitions, sign-in form remembers preferences | Wrote code and tests | Gave the feature list |
| 2026-12-25 | Tappable dish choices with budget-limited quantity, gradient cards, stop dots, page-turn sound | Wrote code and tests | Gave the feature list |
| 2026-12-25 | Unslop pass: one spacing and corner scale, flat cards, plain inside pages, normal font in chat, no looping motion, side panel only when needed, stylesheet rewritten | Wrote the code | Chose what to tone down |
| 2026-12-25 | Order card and Explore cards restored, menu as dish cards, textured oat beige background | Wrote the code | Reviewed and asked for changes |
| 2026-12-25 | Faint mesh texture; menu set out like a printed menu with availability in green and red | Wrote the code | Reviewed and asked for changes |
| 2026-12-25 | Fixes: asks before emptying the cart, "I'll have" orders, one reminder for missing buttons, clear message when nothing fits, Preferences on every page | Wrote code and tests | Asked for the fixes |
| 2026-12-25 | "Order my usual" (most repeated past basket, then the newest) and Order again button; both only fill the cart and show the bill | Wrote code and tests | Asked for the feature |
| 2026-12-25 | Menu as long gradient cards with hover | Wrote the code | Asked for the design |
| 2026-12-25 | Per-minute limits on sign-up, log-in and chat; read-aloud speaks the dish choices and warns when the device has no voice | Wrote code and tests | Asked for the fixes |
| 2026-12-25 | New palettes: leather and saffron (light), olive diner (dark) | Wrote the code | Chose the palettes |
| 2026-12-25 | Mic button uses Groq Whisper (`GROQ_WHISPER_API_KEY`), browser recognition as fallback | Wrote code and tests | Chose the service and made the key |
| 2026-12-25 | README brought up to date | Wrote it | Asked for it |
| 2026-12-26 | Fixed a rate-limit bypass through a faked forwarded address; updated ARCHITECTURE.md | Wrote code, tests and text | Asked for it |
| 2026-12-26 | Dish illustrations (`frontend/assets/food/`) on the menu cards | Drew them and wired them in | Gave the dish list |
| 2026-12-26 | Cuisine illustrations (`frontend/assets/cuisine/`) on the Explore cards | Drew them and wired them in | Asked for them |
| 2026-12-26 | Meal time, weather (Open-Meteo) and busy-hour note; click, warning and error sounds; slide-down, tick, bounce and shuffle animations; over-budget warning before ordering | Wrote code and tests | Gave the list |
| 2026-12-26 | Elastic budget slider, edge rubber band on pages, fade-out ticks, in and out transitions for Preferences and Details | Wrote the code | Asked for the effects |
| 2026-12-26 | Fixed Genie saying there was no order: order-status questions are answered from the tracking tool, and the model is told the latest order number | Wrote code and tests | Reported the bug |
| 2026-12-26 | Neon database; the order simulator leaves it alone when no order is in progress | Linked, migrated and wrote the change | Made the Neon project and signed in |
| 2026-12-26 | Ran evals 14 to 23; taught the simulated user to answer dish buttons | Wrote and ran | Asked for the run |
| 2026-12-26 | Ran evals 24 to 40 on Gemini | Wrote and ran | Asked for the run |
| 2026-12-26 | Fixed searches by diet words (evals 16 and 23) and reran them | Wrote code and tests, ran | Asked for the fix |

</details>
