# Architecture

One Python process (FastAPI) serves the REST API, the MCP server and the chat page.
The page is written in Next.js and exported to static files at build time, so no Node
server runs in production.

## Components

```mermaid
flowchart LR
  browser[Web page] -->|"POST /api/chat (SSE)"| chat[Chat route]
  browser -->|/api/...| routes[REST routes]
  browser -->|"POST /api/transcribe"| speech[Speech route]
  speech --> whisper[(Groq Whisper)]
  client[Any MCP client] -->|"/mcp + bearer token"| mcp[MCP server: 8 tools]
  chat --> agent[Genie agent<br/>order state machine]
  agent <-->|OpenAI format| llm[(LLM: Gemini, Groq<br/>or OpenRouter)]
  agent -->|MCP client, in memory| mcp
  mcp --> services[Services:<br/>search, cart, orders, confirmations]
  routes --> services
  services --> guard[guardrails.py]
  services --> db[(Postgres)]
  sim[Order simulator] --> services
```

The rule behind the layout: **MCP and REST call the same services, and the services call
the guardrails.** There is no second path to an order that could skip a rule. The agent
reaches the cart and orders through MCP like any outside client, with two exceptions in the
chat route, both run before the agent:

- restrictions the user states, such as "no peanuts", are saved to the profile;
- "order my usual" refills the cart with the same service the "Order again" button uses,
  which checks that the restaurant is open, in your city, and every dish safe for you.

## Choosing, then ordering

Code sorts each message into one of two kinds:

| Message | What the model may do | What the user sees |
|---|---|---|
| A wish: "I want egg food" | search and read menus; `show_choices` | up to three dish buttons with quantities |
| A command: "order two dosas" | also `add_to_cart`, `preview_order` | the bill |

`show_choices` is not an MCP tool: the app answers it itself and builds buttons only from
dishes the model looked up. A tapped button adds the dish and shows the bill with no model
call. If the cart holds another restaurant's food, the app asks before emptying it.

The split is a keyword rule, so it can guess wrong. A wrong guess costs one extra tap,
never an unwanted order.

## Placing an order

```mermaid
sequenceDiagram
  actor U as User
  participant A as Genie (code)
  participant M as LLM
  participant T as MCP tools
  U->>A: "order something spicy under 300"
  loop until the model is done
    A->>M: messages and tools (no place_order)
    M-->>A: tool calls
    A->>T: search, menu, add_to_cart
  end
  A->>T: preview_order
  T-->>A: confirmation_id (kept in code)
  A-->>U: preview written by code
  U->>A: "yes"
  Note over A: no model call here
  A->>T: place_order(confirmation_id)
  T-->>A: order, or a refusal
```

A confirmation id is random, stored in the database, tied to one user and a hash of the
cart, prices and address, valid 5 minutes and usable once. `place_order` also re-checks
opening, allergens and diet, and needs a second flag above ₹2,000.

## Data model

```mermaid
erDiagram
  users ||--o{ auth_tokens : has
  users ||--o| carts : has
  users ||--o{ confirmations : gets
  users ||--o{ orders : places
  restaurants ||--o{ dishes : serves
  restaurants |o--o{ carts : "is in"
  restaurants ||--o{ orders : receives
  carts ||--o{ cart_items : holds
  dishes ||--o{ cart_items : in
  orders ||--o{ order_items : has
  dishes ||--o{ order_items : in
  confirmations ||--o| orders : authorises
```

- `carts.user_id` is unique: one cart per user.
- `orders.confirmation_id` is unique: the database refuses a second order for one approval.
- `order_items` copies name and price, so old orders do not change with the menu.
- Passwords are argon2 hashes; tokens are stored as SHA-256 hashes.
- Every query for private data filters by the user taken from the token.

## Safety layers

1. **Text cleaning.** Restaurant and dish text matching an injection pattern is dropped
   and logged before it leaves a service.
2. **Dish rules.** Allergen and diet checks on add, preview and place.
3. **State machine.** The model cannot place an order or see a confirmation id.

Layer 1 is pattern matching and can be beaten. Layers 2 and 3 do not depend on it.

## Trade-offs

| Choice | Why | Cost |
|---|---|---|
| Stateless MCP | restarts lose no sessions; each request proves who it is | no server-initiated messages |
| Chat memory in the process | simple, no extra table | lost on restart; one instance only |
| Rate limits in the process | no extra service to run | reset on restart; one instance only |
| Agent is an in-memory MCP client | same protocol and checks as outsiders, no URL to configure | some overhead per turn |
| Free LLM and speech tiers | no money to spend | daily limits, sometimes busy |
| Read-aloud in the browser | free, no key | voices depend on the device |
| Budget warns, does not block | the brief asks to flag it | a user can approve an over-budget cart |
| Straight-line distance at 25 km/h | no map service | ETAs are estimates |
| Orders only from your own city | cross-city delivery makes no sense | stricter than the brief |
| `open_hours` not enforced | avoids results that change with the time of day | only `is_open` blocks orders |

## Rate limits

Per minute: 60 sign-ups or eval tokens and 10 log-in tries per address; 20 chat messages
and 10 recordings per user.

An address is only as good as where it is read from. `X-Forwarded-For` can be written by
the caller, so it is ignored unless `TRUSTED_PROXY_HOPS` says how many proxies sit in front.
The app then counts that many entries from the right, which the proxies added themselves.
The value of 1 for Render is not yet checked against the live service. If Render adds more
than one entry, callers would share a limit: stricter than intended, but not bypassable.
Check after deploying, by logging the header once.

## Known gaps

- `POST /api/eval/token` needs no auth (the contract requires it). The limit slows, but does
  not stop, someone creating users and spending the shared model quota.
- `POST /api/orders/{id}/advance` lets a user move their own order (a simulator control).
- Allergens outside the dataset's seven are only matched against dish names.
- Recordings and, in some browsers, read speech go to a third party (Groq or the browser maker).

## Deployment

Render (free Docker web service) runs the app; Neon (free) holds Postgres. Render's own
free database expires after 30 days, too soon for this project. The free web service
sleeps after 15 idle minutes and takes about a minute to wake. The order simulator
pauses while it sleeps. On each start the container runs the migration and the seed,
both safe to repeat.

The simulator only queries the database while an order is in progress (and once at
start, in case a restart left one half way). With no orders moving, Neon can suspend.
