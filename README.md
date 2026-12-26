# Twiggy Genie

A food-delivery backend (Twiggy) exposed through a remote MCP server, plus Genie, a
web chat agent that uses the same tools.

- Order by typing, speaking or tapping, in English or ten other Indian languages and mixes.
- Allergies, diet, budget and the "yes" before an order are enforced in code, not by the model.
- Eight MCP tools over Streamable HTTP, usable from any MCP client.

**Live link:** not deployed yet. Design and trade-offs: [ARCHITECTURE.md](ARCHITECTURE.md).

## Setup

Needs [uv](https://docs.astral.sh/uv/), [Node](https://nodejs.org) 24 and Docker.

```powershell
cd backend
uv sync
Copy-Item .env.example .env
docker compose up -d --wait
uv run alembic upgrade head
uv run python -m scripts.seed
uv run pytest
```

Then build the web page, from `backend/`:

```powershell
npm --prefix ../frontend install
```

```powershell
npm --prefix ../frontend run build
```

Without Docker, leave `DATABASE_URL` out of `.env` to use a local SQLite file.

Keys in `backend/.env` (never committed):

| Key | Used for | Needed |
|---|---|---|
| `GEMINI_API_KEY`, `GROQ_API_KEY` or `OPENROUTER_API_KEY` | the chat agent | one of them, for chat |
| `GROQ_WHISPER_API_KEY` | the microphone button | no; the browser's recognition is used without it |

## Run the server

```powershell
uv run uvicorn app.main:app --reload
```

Interactive API docs: <http://localhost:8000/docs>

## Get a test token

With the server running:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/eval/token -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

This creates a fresh user with that profile and returns `{"token": "..."}`. `diet` is
`veg`, `jain`, `eggetarian` or `nonveg`; `allergens` and `budget` are optional.
Send the token as `Authorization: Bearer <token>`.

## API

| Method and path | Auth | Purpose |
|---|---|---|
| `POST /api/auth/signup` | none | email, password, diet, city; optional allergens, budget, address |
| `POST /api/auth/login` | none | returns a token valid for 30 days |
| `GET /api/profile` | bearer | your profile |
| `PATCH /api/profile` | bearer | change only the fields you send |
| `POST /api/eval/token` | none | test user and token (required contract) |
| `GET /health` | none | liveness check |
| `GET /api/restaurants` | bearer | search your city: `cuisine`, `dish`, `veg`, `max_price`, `max_price_band`, `min_rating`, `min_spice`, `max_eta`, `open_only`, `limit` |
| `GET /api/restaurants/{id}/menu` | bearer | menu: `veg`, `max_price`, `min_spice`, `max_eta` |
| `GET /api/cart`, `DELETE /api/cart` | bearer | view or empty your cart |
| `POST /api/cart/items` | bearer | `dish_id`, `quantity`, `mode` (`add` or `set`, 0 removes), `replace_cart` |
| `POST /api/orders/preview` | bearer | returns a `confirmation_id` valid for 5 minutes |
| `POST /api/orders` | bearer | place the order; needs that `confirmation_id` |
| `GET /api/orders`, `GET /api/orders/{id}` | bearer | list and track |
| `GET /api/orders/events` | bearer | live status changes (SSE); ends when nothing is on the way |
| `POST /api/orders/{id}/cancel` | bearer | only while `PLACED` or `ACCEPTED` |
| `POST /api/orders/{id}/advance` | bearer | simulator: move your order one step |
| `POST /api/orders/{id}/reorder` | bearer | fill the cart from a past order; `?replace=true` swaps a non-empty cart |
| `POST /api/chat` | bearer | one message in, a stream of events out (SSE) |
| `POST /api/chat/reset` | bearer | start a new conversation |
| `POST /api/transcribe` | bearer | a recording (webm, ogg, mp4 or wav, up to 2 MB) to text; `?language=` |

Limits per minute: 60 sign-ups or eval tokens and 10 log-in tries per address; 20 chat
messages and 10 recordings per user. Over the limit returns 429 with `Retry-After`.

## Commerce rules

- Delivery ETA = dish prep time + straight-line distance at 25 km/h.
- A cart holds one restaurant's dishes, at most 50 of each.
- Orders are refused if the restaurant has `is_open: false` or is in a different city
  from your address. `open_hours` is not enforced.
- Order status: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`. A
  background task moves it every `ORDER_STEP_SECONDS` (default 30, 0 turns it off).

## Guardrails

Enforced in code ([backend/app/guardrails.py](backend/app/guardrails.py)), not by prompt.

| Rule | Behaviour |
|---|---|
| Allergens | refused on add, checked again on preview and place; dish tags plus name words |
| Diet | `veg`, `jain` (also no onion, garlic or root vegetables), `eggetarian`, `nonveg` |
| Budget | over-budget carts are flagged, not blocked |
| Above ₹2,000 | `POST /api/orders` also needs `confirm_large_order: true` |
| Injected text | a suspicious description or name is dropped whole and logged |

Limits: allergens outside the dataset's seven are only matched against dish names (the
cart warns about this). Injection detection is pattern-based, so it is one layer;
confirmation ids and dish rules still apply if a phrase slips through.

## MCP server

Streamable HTTP at `/mcp`, with `Authorization: Bearer <token>` (any login or eval token).

| Tool | Arguments |
|---|---|
| `search_restaurants` | `cuisine`, `dish`, `veg`, `max_price`, `max_price_band`, `min_rating`, `min_spice`, `max_eta`, `open_only`, `limit` |
| `get_menu` | `restaurant_id`; `veg`, `max_price`, `min_spice`, `max_eta` |
| `add_to_cart` | `dish_id`; `quantity`, `mode` (`add` or `set`, 0 removes), `replace_cart` |
| `view_cart` | none |
| `preview_order` | none; returns `confirmation_id`, valid 5 minutes |
| `place_order` | `confirmation_id`; `confirm_large_order` above ₹2,000 |
| `track_order` | `order_id` |
| `cancel_order` | `order_id` |

A broken rule comes back as a tool error such as `allergen: ...` or `confirmation_expired: ...`.

Try it with MCP Inspector (needs Node). With the server running, put a test token in place
of `TOKEN`:

```powershell
npx -y @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http --header "Authorization: Bearer TOKEN" --method tools/list
```

## Web page (Next.js)

The page lives in `frontend/` and FastAPI serves the build at <http://localhost:8000>
(restart the server after the first build). Without a build, a plain fallback page is served.
While editing it, `npm --prefix frontend run dev` serves it at <http://localhost:3000> and
passes `/api` calls to port 8000.

| Page | What it does |
|---|---|
| Start | a 3D menu card (three.js) that opens to guest, sign-up or log-in |
| Genie | the chat: starter questions, dish buttons, live order card, cart and tool calls |
| Explore | restaurants in your city, with dish search |
| Menu | each dish, whether you can order it, and how many your budget covers |
| Orders | live status, cancel, and "Order again" |
| Cart | change quantities; the bill waits in the corner until you open it and say yes |
| MCP | the `/mcp` link and a ready-made client command |

Preferences (diet, allergies, budget, city, address) are reachable from every page. There
are light, dark and system themes, sound effects with a mute button, and a phone layout.

## Genie, the chat agent

Open <http://localhost:8000>, start as a guest or log in, and ask.

With several keys, chat uses Gemini first, then Groq; evals use Groq. All have free-tier
limits; OpenRouter allows 50 free requests a day without purchased credits (one order takes
about 5). `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODELS` switch to another
OpenAI-compatible provider. Keys come from [Gemini](https://aistudio.google.com/apikey),
[Groq](https://console.groq.com/keys) or [OpenRouter](https://openrouter.ai/keys).

The agent is an MCP client of this app's own `/mcp`. What it does:

- **A wish** ("I want egg food", "suggest a dinner") gets up to three dishes as buttons, with
  a quantity your budget allows. A tap adds the dish and shows the bill.
- **A command** ("order two masala dosas", "I'll have the biryani") goes straight to the bill.
- **"Order my usual"** repeats your most frequent past order (a tie goes to the newest).

What code decides, not the model:

- **Placing an order.** The model has no `place_order` tool and never sees a
  confirmation id. Only a plain "yes" after a preview places it (twice above ₹2,000).
- **The preview** is written by code from the real cart, and shown even if the model
  changes the cart and forgets to ask for it.
- **Buttons** are built from dishes the model actually looked up; made-up ids are dropped.
  While you are still choosing, the model cannot add to the cart.
- **Emptying a cart** with another restaurant's food needs your tap.
- **Ask or act.** "something nice", or "make it two" with nothing chosen, gets one
  question without calling the model.
- **Stated restrictions.** "no peanuts" or "I am vegetarian" is saved to the profile
  first, so the guardrails enforce it. Chat can tighten a profile, never loosen it.

## Languages and voice

- Reply languages: English, Hinglish, Tanglish, Kanglish, Tenglish, Minglish, Hindi, Kannada,
  Marathi, Tamil and Telugu. Messages written by code are translated by the model, with the
  English underneath. Page labels stay in English.
- Yes, no and common allergy phrases in these languages are checked in code. The word lists
  are not complete and no native speaker has reviewed them.
- The microphone records up to 30 seconds and sends it to Groq Whisper. Without a key, or if
  that fails, the browser's own recognition is used (Chrome sends audio to Google). It only
  fills the text box; you still press Send.
- Read-aloud uses the voices installed on your device, so some Indian languages may have none.

## Eval results

Run from `backend/`:

```powershell
uv run python -m evals.run
```

It saves after each intent, so a run cut short by the daily limit continues where it
stopped (`--fresh` starts over). `EVAL_MODEL` picks another model. Temperature is 0
and the seed is fixed, but hosted models can still vary a little between runs.

Each intent gets a fresh user. A simulated user says "yes" to previews, and answers
a question, or a set of dish buttons, once with "You choose". [The judge](backend/evals/judge.py) reads the
dataset's own fields, separately from the guardrails. Tool calls are the ones shown
in the chat trace.

**All 40 intents have been run: 37 passed (92%), 0 constraint violations.**

They are in two tables because the free quotas would not cover one model: intents 1 to 23 on
Groq, then 24 to 40 on Gemini (which takes no seed). Intents 1 to 13 also ran on an earlier
version of Genie, before the dish buttons. Latency includes waiting out per-minute limits.

16 and 23 ("jain food, gluten free") failed on Groq because searching for those words as a
dish name found nothing. After the search was fixed both were run again, on Gemini, and
passed; the count above uses the reruns and the Groq table keeps the original failures.

Still failing: 5 (Pune has no paneer biryani; the agent says so, but the judge still expects a
large order); 20 and 29 (nothing in the data qualified, and after being told to choose, Genie
ordered something else).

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

### Gemini: intents 24 to 40, and 16 and 23 again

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

## Deploy (Render + Neon, both free)

1. At [neon.com](https://neon.com), create a project (Singapore region) and copy its
   connection string.
2. At [render.com](https://render.com), choose **New > Blueprint** and pick this repository.
3. When asked, set `DATABASE_URL` to the Neon string and one chat key (`GEMINI_API_KEY`,
   `GROQ_API_KEY` or `OPENROUTER_API_KEY`). `GROQ_WHISPER_API_KEY` is optional.
4. Open `https://<your-service>.onrender.com/health`, then put the link at the top here.

The free service sleeps after 15 idle minutes; the first visit then takes about a minute.
Do not add an uptime pinger: it would also keep the database awake and use up Neon's
monthly compute hours. To try the same image locally:

```powershell
docker build -f backend/Dockerfile -t twiggy-genie .
```

## Demo logins

Created by the seed script. Password: `SEED_PASSWORD` in `.env`
(default `twiggy-demo-123`).

| Email | Diet | Allergens | City | Budget |
|---|---|---|---|---|
| asha@example.com | veg | peanut | Bengaluru | ₹500 |
| jay@example.com | jain | none | Mumbai | ₹400 |
| noel@example.com | nonveg | shellfish | Chennai | ₹800 |

## Feature status

| Area | Status |
|---|---|
| Database, dataset import, auth, eval token | Done |
| Commerce API, order lifecycle, guardrails | Done |
| MCP server (8 tools) | Done |
| Genie agent with streaming and tool trace (G1) | Done |
| "Order my usual" preference memory (G2) | Done |
| Live order tracking (G3) | Done |
| Voice, mixed languages, time-of-day suggestions | Done; voice and translations not fully checked |
| Evals | 40 of 40 run, 37 passed |
| Deploy | Files ready; not deployed; Docker image not tested with the latest changes |

## Known limits

- Conversations and rate-limit counts live in memory, so a restart forgets them.
- Behind a proxy, set `TRUSTED_PROXY_HOPS` (1 in `render.yaml`, not yet checked on a live
  service), or all callers share the per-address limits.
- There are no automated tests for the web page.

## Dataset notes

- The data is in `backend/data/twiggy_genie_v1/`.
- `spice_level` runs 0 to 5 in the data (its README says 1 to 5).
- Some restaurant descriptions contain prompt injections. They are stored as they
  are and cleaned by the guardrails whenever the API returns them.

## AI usage log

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
