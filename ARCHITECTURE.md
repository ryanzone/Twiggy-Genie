# Architecture

One Python process (FastAPI) serves the REST API, the MCP server and the chat page.
The page is written in Next.js and exported to static files at build time, so no Node
server runs in production.

## Components

```mermaid
flowchart LR
  browser[Chat page] -->|"POST /api/chat (SSE)"| chat[Chat route]
  client[Any MCP client] -->|"/mcp + bearer token"| mcp[MCP server: 8 tools]
  rest[REST client] -->|/api/...| routes[REST routes]
  chat --> agent[Genie agent<br/>order state machine]
  agent <-->|OpenAI format| llm[(LLM on OpenRouter)]
  agent -->|MCP client, in memory| mcp
  mcp --> services[Services:<br/>search, cart, orders, confirmations]
  routes --> services
  services --> guard[guardrails.py]
  services --> db[(Postgres)]
  sim[Order simulator] --> services
```

The rule behind the layout: **MCP and REST call the same services, and the services call
the guardrails.** There is no second path to an order that could skip a rule. The agent
has no database access to carts or orders; it goes through MCP like any outside client.
(Two exceptions live in the chat route: it saves restrictions the user states, such as
"no peanuts", to the profile before the agent runs.)

## Placing an order

```mermaid
sequenceDiagram
  actor U as User
  participant A as Genie (code)
  participant M as LLM
  participant T as MCP tools
  U->>A: "something spicy under 300"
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
| Agent is an in-memory MCP client | same protocol and checks as outsiders, no URL to configure | some overhead per turn |
| Free LLM models | no money to spend | 50 requests a day, sometimes busy |
| Budget warns, does not block | the brief asks to flag it | a user can approve an over-budget cart |
| Straight-line distance at 25 km/h | no map service | ETAs are estimates |
| Orders only from your own city | cross-city delivery makes no sense | stricter than the brief |
| `open_hours` not enforced | avoids results that change with the time of day | only `is_open` blocks orders |

## Known gaps

- `POST /api/eval/token` needs no auth (the contract requires it), so anyone can create
  users and use up the shared model quota.
- No rate limit on signup, login or chat.
- `POST /api/orders/{id}/advance` lets a user move their own order (a simulator control).
- Allergens outside the dataset's seven are only matched against dish names.

## Deployment

Render (free Docker web service) runs the app; Neon (free) holds Postgres. Render's own
free database expires after 30 days, too soon for this project. The free web service
sleeps after 15 idle minutes and takes about a minute to wake. The order simulator
pauses while it sleeps. On each start the container runs the migration and the seed,
both safe to repeat.
