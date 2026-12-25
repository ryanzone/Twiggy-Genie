"""POST /api/chat: one user message in, a stream of events out (Server-Sent Events).

Events: notice, tool_call, tool_result, cart, token, reply, done.
"""

import asyncio
import json
import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent import decide
from app.agent.genie import MOST_PORTIONS, Conversation, Turn
from app.agent.llm import LLMError
from app.agent.tools import connect
from app.deps import CurrentUser, SessionDep
from app.languages import LANGUAGES
from app.models import User
from app.ratelimit import CHATS
from app.schemas.profile import ProfileUpdate
from app.services import orders
from app.services.auth import update_profile
from app.services.errors import CommerceError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat")

# Most chats kept in memory.
MAX_CONVERSATIONS = 500  # kept in memory; a restart forgets them


# A dish tapped on a button.
class Choice(BaseModel):
    dish_id: str = Field(min_length=1, max_length=10)
    quantity: int = Field(ge=1, le=MOST_PORTIONS)
    replace: bool = False  # the user agreed to empty the cart


# What the user sends.
class ChatMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    language: str = Field("en", pattern=f"^({'|'.join(LANGUAGES)})$")
    choice: Choice | None = None
    replace_cart: bool = False  # agreed: swap the cart for "my usual"


# Save "no peanuts" to the profile first.
def save_stated_restrictions(session: Session, user: User, text: str) -> list[str]:
    """"no peanuts" in chat goes into the profile, where the guardrails enforce it."""
    changes, notices = {}, []
    new = [a for a in decide.stated_allergens(text) if a not in user.allergens]
    if new:
        changes["allergens"] = [*user.allergens, *new]
        notices.append(f"Added {', '.join(new)} to your allergies.")
    diet = decide.stricter_diet(user.diet, text)
    if diet:
        changes["diet"] = diet
        notices.append(f"Set your diet to {diet}.")
    if changes:
        update_profile(session, user, ProfileUpdate(**changes))
    return notices


# "Order my usual": fill the cart from a past order. Returns what stopped it, if anything.
def fill_usual(session: Session, user: User, replace: bool) -> tuple[str, bool]:
    order_id = orders.usual_order(session, user)
    if order_id is None:
        return "You have no past orders yet, so I do not know your usual.", False
    try:
        orders.reorder(session, user, order_id, replace)
    except CommerceError as error:
        if error.code == "cart_not_empty":
            return "Your cart has other dishes. Replace them with your usual?", True
        return f"I cannot repeat your usual: {error.message}.", False
    return "", False


# The chat address.
@router.post("")
async def chat(data: ChatMessage, request: Request, user: CurrentUser,
               session: SessionDep) -> StreamingResponse:
    app = request.app
    if app.state.llm is None:
        raise HTTPException(503, "the chat assistant has no model key configured")
    app.state.limiter.check(("chat", user.id), CHATS)
    notices = save_stated_restrictions(session, user, data.message)
    token = request.headers["authorization"].split(" ", 1)[1]
    conversations: dict[int, Conversation] = app.state.conversations
    conversation = conversations.setdefault(user.id, Conversation())
    while len(conversations) > MAX_CONVERSATIONS:
        del conversations[next(iter(conversations))]  # the oldest

    usual = None
    if data.choice is None and decide.wants_usual(data.message):
        usual = fill_usual(session, user, data.replace_cart)

    # The turn runs as its own task and puts events on a queue; the response reads
    # them. The MCP client must be opened and closed within one task.
    # Messages waiting to be sent to the screen.
    events: asyncio.Queue[dict | None] = asyncio.Queue()
    emit = events.put_nowait

    # Do the work in the background.
    async def run_turn():
        try:
            async with conversation.lock, connect(app, token) as tools:
                conversation.language = data.language
                turn = Turn(conversation, tools, app.state.llm, emit)
                try:
                    if usual:
                        problem, ask_to_replace = usual
                        if ask_to_replace:
                            emit({"type": "replace_cart", "body": {"replace_cart": True}})
                        answer = await turn.show_bill(data.message, problem)
                    elif data.choice:
                        answer = await turn.choose(data.choice.dish_id, data.choice.quantity,
                                               data.choice.replace)
                    else:
                        answer = await turn.run(data.message)
                except LLMError as error:
                    answer = str(error)
                conversation.asked = answer.rstrip().endswith("?")
                emit({"type": "reply", "text": answer})
                emit({"type": "done", "stats": turn.stats,
                      "awaiting_confirmation": conversation.pending is not None})
        except Exception:
            log.exception("chat turn failed")
            emit({"type": "reply", "text": "Something went wrong. Please try again."})
        finally:
            events.put_nowait(None)

    for notice in notices:
        emit({"type": "notice", "text": notice})
    task = asyncio.create_task(run_turn())

    # Send each update as soon as it is ready.
    async def stream():
        while (event := await events.get()) is not None:
            yield f"data: {json.dumps(event)}\n\n"
        await task

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# Start a new chat.
@router.post("/reset", status_code=204)
def reset(request: Request, user: CurrentUser) -> None:
    request.app.state.conversations.pop(user.id, None)
