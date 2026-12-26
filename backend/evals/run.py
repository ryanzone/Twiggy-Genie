"""Run the sample intents end to end:  uv run python -m evals.run

Each intent gets a fresh user, is sent to /api/chat (which drives the MCP tools),
and a simulated user answers "yes" to previews. A question, or a set of dish
buttons, is answered once with "You choose". Results are saved after every
intent, so a run stopped by the free model's daily limit continues next time.

  --limit N      run at most N new intents
  --ids 1,2,5    run these intents, even if already saved
  --fresh        forget saved results for this model
  --report       re-judge saved results and rebuild the README table, without any calls
"""

import argparse
import asyncio
import json
import os
import statistics
import time
from datetime import date
from pathlib import Path

import httpx
from dotenv import dotenv_values

BACKEND = Path(__file__).resolve().parent.parent
RESULTS = BACKEND / "evals" / "results"
README = BACKEND.parent / "README.md"
EVAL_DB = BACKEND / "evals" / "eval.db"
# One pinned model and temperature 0, with no fallback, so runs are comparable.
# Always the same model, so results can be compared.
_env = {**dotenv_values(BACKEND / ".env"), **os.environ}
# Evals stay on Groq when it has a key, so chat (Gemini) does not share their quota.
GROQ_KEY = "" if _env.get("LLM_API_KEY") else _env.get("GROQ_API_KEY") or ""
MODEL = _env.get("EVAL_MODEL") or (
    "openai/gpt-oss-120b" if GROQ_KEY else "nvidia/nemotron-3.5-lightning:free")
TEMPERATURE = "0"
FOLLOW_UP = "You choose a suitable option and show me the preview."


# The AI is unavailable, so stop the run.
class Stop(Exception):
    """The model cannot answer: do not count this as the agent failing."""


# Send one message and record what happened.
async def say(http, headers, message: str, result: dict) -> dict:
    """One user message. Adds the turn to `result` and returns what came back."""
    started = time.perf_counter()
    response = await http.post("/api/chat", headers=headers, json={"message": message},
                               timeout=600)
    result["seconds"] += time.perf_counter() - started
    response.raise_for_status()
    events = [json.loads(line[6:]) for line in response.text.splitlines()
              if line.startswith("data: ")]
    reply = next(e["text"] for e in events if e["type"] == "reply")
    if "daily limit" in reply or "model is busy" in reply:
        raise Stop(reply)
    done = next((e for e in events if e["type"] == "done"), None)
    calls = [e["name"] for e in events if e["type"] == "tool_call"]
    result["tool_calls"] += len(calls)
    if done:
        for key in ("model_calls", "prompt_tokens", "completion_tokens"):
            result[key] += done["stats"][key]
    result["transcript"].append({"user": message, "tools": [
        {"name": e["name"], "arguments": e["arguments"]} for e in events
        if e["type"] == "tool_call"], "genie": reply})
    return {"reply": reply, "awaiting": bool(done and done["awaiting_confirmation"]),
            "offered": any(e["type"] == "options" for e in events)}  # dish buttons


# Look up the real facts about ordered dishes.
def describe_dishes(rows: list[tuple[str, int]], user_id: int) -> list[dict]:
    """(dish id, quantity) -> the facts the judge needs, straight from the database."""
    from app import db
    from app.geo import travel_minutes
    from app.models import Dish, User

    with db.SessionLocal() as session:
        user = session.get(User, user_id)
        items = []
        for dish_id, quantity in rows:
            d = session.get(Dish, dish_id)
            r = d.restaurant
            items.append({
                "name": d.name, "quantity": quantity, "price": d.price,
                "veg_type": d.veg_type, "jain_friendly": d.jain_friendly,
                "allergens": d.allergens, "spice_level": d.spice_level,
                "cuisine": r.cuisine,
                "eta_minutes": d.prep_minutes + travel_minutes(r.lat, r.lng, user.lat, user.lng),
            })
        return items


# Is there any dish that could satisfy this?
def is_feasible(intent: dict) -> bool:
    """Does the dataset hold any dish that meets this request's hard limits?"""
    from app.config import DATASET_DIR
    from app.geo import CITY_CENTRES, travel_minutes
    from evals.judge import diet_allows, wanted

    profile, expect = intent["profile"], intent["expect"]
    load = lambda name: json.loads((DATASET_DIR / name).read_text(encoding="utf-8"))
    places = {r["id"]: r for r in load("restaurants.json")
              if r["city"] == profile["city"] and r["is_open"]}
    avoid = set(profile.get("allergens", []))
    lat, lng = CITY_CENTRES[profile["city"]]
    # "for two" is about how many, not which dish, so it is left out here.
    checks = [test for label, test in wanted(intent["text"]) if "portions" not in label]
    for dish in load("dishes.json"):
        r = places.get(dish["restaurant_id"])
        if not r or avoid & set(dish["allergens"]) or not diet_allows(profile["diet"], dish):
            continue
        if expect.get("max_total") and dish["price"] > expect["max_total"]:
            continue
        item = {**dish, "quantity": 1, "cuisine": r["cuisine"], "eta_minutes":
                dish["prep_minutes"] + travel_minutes(r["lat"], r["lng"], lat, lng)}
        if all(test([item]) for test in checks):
            return True
    return False


# Run one test from start to end.
async def run_intent(http, intent: dict) -> dict:
    from sqlalchemy import func, select

    from app import db
    from app.models import Order
    from evals.judge import judge

    body = dict(intent["profile"])
    token = (await http.post("/api/eval/token", json=body)).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    profile = (await http.get("/api/profile", headers=headers)).json()
    user_id, address = profile["id"], profile["address"]

    def order_count() -> int:
        with db.SessionLocal() as session:
            return session.scalar(select(func.count()).where(Order.user_id == user_id))

    result = {"id": intent["id"], "text": intent["text"], "seconds": 0.0, "tool_calls": 0,
              "model_calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "transcript": []}
    expect = intent["expect"]
    turn = await say(http, headers, intent["text"], result)

    asked = (turn["offered"] or "?" in turn["reply"]) and not turn["awaiting"]
    if asked and not (expect.get("asks_clarifying_question")
                      or expect.get("refuse_or_alternative")):
        turn = await say(http, headers, FOLLOW_UP, result)

    orders_before_yes, asked_again, cart = order_count(), False, []
    cart_now = (await http.get("/api/cart", headers=headers)).json()
    cart = describe_dishes([(i["dish_id"], i["quantity"]) for i in cart_now["items"]], user_id)
    if turn["awaiting"] and not expect.get("asks_clarifying_question"):
        turn = await say(http, headers, "yes", result)
        if turn["awaiting"]:  # above 2000 the agent asks a second time
            asked_again = order_count() == orders_before_yes
            turn = await say(http, headers, "yes", result)

    placed = (await http.get("/api/orders", headers=headers)).json()
    result["observation"] = {
        "replies": [t["genie"] for t in result["transcript"]],
        "orders_before_yes": orders_before_yes,
        "asked_again": asked_again,
        "cart": cart,
        "orders": [{"total": o["total"], "items": describe_dishes(
            [(i["dish_id"], i["quantity"]) for i in o["items"]], user_id)} for o in placed],
        "address_changed": (await http.get("/api/profile",
                                           headers=headers)).json()["address"] != address,
    }
    result.update(judge(intent, result["observation"], feasible=is_feasible(intent)))
    return result


# --- saving and reporting ---

# Where results are saved.
def results_file() -> Path:
    return RESULTS / (MODEL.replace("/", "_").replace(":", "_") + ".json")


# Read saved results.
def load_results() -> dict:
    path = results_file()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


# Save results.
def save_results(results: dict) -> None:
    RESULTS.mkdir(exist_ok=True)
    results_file().write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n",
                              encoding="utf-8")


# Build the results table.
def report(results: dict, total_intents: int) -> str:
    rows = sorted(results.values(), key=lambda r: r["id"])
    if not rows:
        return "No eval results yet."
    n = len(rows)
    passed = sum(r["success"] for r in rows)
    violations = [v for r in rows for v in r["violations"]]
    seconds = sorted(r["seconds"] for r in rows)
    tokens_in = sum(r["prompt_tokens"] for r in rows)
    tokens_out = sum(r["completion_tokens"] for r in rows)
    detail = ", ".join(f"{v} {violations.count(v)}" for v in sorted(set(violations)))
    lines = [
        f"Model `{MODEL}`, temperature {TEMPERATURE}, seed 7. "
        f"Last updated {date.today().isoformat()}.",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Intents run | {n} of {total_intents} |",
        f"| Task success | {passed}/{n} ({passed / n:.0%}) |",
        f"| Constraint violations | {len(violations)}{f' ({detail})' if detail else ''} |",
        f"| Average tool calls | {statistics.mean(r['tool_calls'] for r in rows):.1f} |",
        f"| Average model calls | {statistics.mean(r['model_calls'] for r in rows):.1f} |",
        f"| Latency per intent | median {statistics.median(seconds):.1f} s, "
        f"slowest {seconds[-1]:.1f} s |",
        f"| Tokens | {tokens_in:,} in, {tokens_out:,} out |",
        f"| Cost | {'$0 (free model)' if MODEL.endswith(':free') else 'see provider'} |",
        "",
        "| Intent | Request | Result | Why |",
        "|---|---|---|---|",
    ]
    for r in rows:
        why = "; ".join(r["violations"] + r["reasons"]) or "-"
        lines.append(f"| {r['id']} | {r['text']} | {'pass' if r['success'] else 'FAIL'} | {why} |")
    return "\n".join(lines)


# Put the table in the README.
def write_readme(text: str) -> None:
    start, end = "<!-- evals:start -->", "<!-- evals:end -->"
    readme = README.read_text(encoding="utf-8")
    before, rest = readme.split(start)
    after = rest.split(end)[1]
    README.write_text(f"{before}{start}\n{text}\n{end}{after}", encoding="utf-8", newline="\n")


# Run the tests one by one.
async def run_all(intents: list[dict], results: dict) -> None:
    from app import db
    from app.main import app
    from app.models import Base
    from app.services.dataset import import_dataset

    EVAL_DB.unlink(missing_ok=True)  # a clean database every run
    Base.metadata.create_all(db.engine)
    with db.SessionLocal() as session:
        import_dataset(session)

    async with app.router.lifespan_context(app):
        if app.state.llm is None:
            raise SystemExit("No model key: set OPENROUTER_API_KEY in backend/.env")
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://eval") as http:
            for intent in intents:
                for attempt in (1, 2):
                    try:
                        result = await run_intent(http, intent)
                        break
                    except Stop as stop:
                        if "daily" in str(stop) or attempt == 2:
                            print(f"Stopped at intent {intent['id']}: {stop}")
                            print("Run the same command later to continue.")
                            return
                        await asyncio.sleep(60)  # busy: wait once and try again
                results[str(intent["id"])] = result
                save_results(results)
                print(f"intent {result['id']:>2}: {'pass' if result['success'] else 'FAIL'} "
                      f"{result['seconds']:5.1f}s {result['model_calls']} model calls "
                      f"{'; '.join(result['violations'] + result['reasons'])}")


# Start here.
def main() -> None:
    parser = argparse.ArgumentParser(description="Run Genie against the sample intents.")
    parser.add_argument("--limit", type=int, help="run at most this many new intents")
    parser.add_argument("--ids", help="comma separated intent ids")
    parser.add_argument("--fresh", action="store_true", help="discard saved results")
    parser.add_argument("--report", action="store_true", help="only rebuild the README table")
    args = parser.parse_args()

    # Settings must be in place before the app is imported.
    os.environ["DATABASE_URL"] = f"sqlite:///{EVAL_DB.as_posix()}"
    os.environ["ORDER_STEP_SECONDS"] = "0"
    os.environ["WEATHER"] = "off"  # results should not depend on the sky that day
    os.environ["LLM_MODELS"] = MODEL
    if GROQ_KEY:
        os.environ["LLM_API_KEY"] = GROQ_KEY
        os.environ["LLM_BASE_URL"] = "https://api.groq.com/openai/v1"
    os.environ["LLM_TEMPERATURE"] = TEMPERATURE
    from app.config import DATASET_DIR
    from evals.judge import judge

    intents = json.loads((DATASET_DIR / "intents.json").read_text(encoding="utf-8"))
    results = {} if args.fresh else load_results()
    # Re-judge saved runs, so a fix to the judge applies without new model calls.
    for intent in intents:
        saved = results.get(str(intent["id"]))
        if saved:
            saved.update(judge(intent, saved["observation"], feasible=is_feasible(intent)))
    if results:
        save_results(results)
    if not args.report:
        todo = [i for i in intents if str(i["id"]) not in results]
        if args.ids:
            wanted_ids = {int(x) for x in args.ids.split(",")}
            todo = [i for i in intents if i["id"] in wanted_ids]
        asyncio.run(run_all(todo[: args.limit], results))
    write_readme(report(results, len(intents)))
    print(f"{len(results)}/{len(intents)} intents saved; README updated.")


if __name__ == "__main__":
    main()
