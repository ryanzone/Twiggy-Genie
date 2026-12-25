// The chat screen: messages on the left; order, cart and tool calls on the right.
import { useCallback, useEffect, useRef, useState } from "react";
import genie from "../../assets/genie.svg";
import { api, readEvents } from "../api";
import BillBook from "./BillBook";
import BillDock from "./BillDock";
import Cart from "./Cart";
import { LANGUAGES, voiceOf } from "./languages";
import Skeleton from "./Skeleton";
import { sound } from "./sounds";
import { speak, useDictation } from "./voice";
import OrderRoute from "./OrderRoute";
import ToolTrace from "./ToolTrace";
import { useOrderTracking } from "./useOrderTracking";

// Things to try, shown before the first message.
const PROMPTS = [
  "Something spicy under ₹300, no peanuts",
  "Paneer dishes that arrive within 30 minutes",
  "Veg dinner for two under ₹600",
];

// The genie in a circle. The drawing is used as a mask, so it takes the theme's colours.
function Face({ small }) {
  return (
    <span className={small ? "face-badge small" : "face-badge"} aria-hidden="true">
      <span style={{ maskImage: `url(${genie.src})` }} />
    </span>
  );
}

// What Genie is doing, in words.
const DOING = {
  search_restaurants: "Looking for restaurants", get_menu: "Reading the menu",
  add_to_cart: "Adding to your cart", view_cart: "Checking your cart",
  preview_order: "Writing your bill", place_order: "Sending your order to the restaurant",
  track_order: "Checking on your order", cancel_order: "Cancelling your order",
};

export default function Chat({ hidden, onProfileChange }) {
  const [doing, setDoing] = useState("");
  const [language, setLanguage] = useState("en");
  const [aloud, setAloud] = useState(false);
  const [messages, setMessages] = useState([]);
  const [calls, setCalls] = useState([]);
  const [cart, setCart] = useState(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false); // show the Yes and No buttons
  const [book, setBook] = useState(false); // the bill book is open
  const [order, setOrder] = useState(null); // the newest order being followed
  const [details, setDetails] = useState(false); // phones: show cart and tool calls
  const nextKey = useRef(0);
  const list = useRef(null);

  const message = useCallback(
    (who, body) => ({ key: ++nextKey.current, who, text: body }),
    [],
  );
  const announce = useCallback(
    (body) => setMessages((all) => [...all, message("notice", body)]),
    [message],
  );
  // An older order's news must not replace a newer one on the route.
  const follow = useCallback(
    (next) => setOrder((now) => (!now || next.id >= now.id ? next : now)),
    [],
  );
  const watchOrders = useOrderTracking(announce, follow);

  // Also runs when you come back: the cart may have changed on another page.
  useEffect(() => {
    if (hidden) return;
    api("/api/cart").then((r) => r.json()).then(setCart).catch(() => {});
    watchOrders();
  }, [hidden, watchOrders]);

  useEffect(() => setLanguage(localStorage.getItem("language") || "en"), []);

  const dictation = useDictation(voiceOf(language), setText);

  // Keep the newest message in view.
  useEffect(() => {
    list.current.scrollTop = list.current.scrollHeight;
  }, [messages]);

  async function say(said) {
    const mine = message("me", said);
    const reply = message("genie", ""); // empty until words arrive: shows the loading bars
    setMessages((all) => [...all, mine, reply]);
    setConfirm(false);
    setBook(false);
    sound("send");
    setBusy(true);
    setDoing("Thinking");
    const show = (body) => setMessages((all) =>
      all.map((m) => (m.key === reply.key ? { ...m, text: body } : m)));
    let streamed = "";
    try {
      const response = await api("/api/chat", {
        method: "POST", body: JSON.stringify({ message: said, language }),
      });
      await readEvents(response, (event) => {
        if (event.type === "token") {
          streamed += event.text;
          show(streamed);
        } else if (event.type === "tool_call") {
          streamed = "";
          show("");
          setDoing(DOING[event.name] ?? "Working");
          const call = { key: ++nextKey.current, name: event.name, arguments: event.arguments };
          setCalls((all) => [...all, call]);
        } else if (event.type === "tool_result") {
          // The result belongs to the newest call.
          if (event.ok && event.name === "place_order") sound("placed");
          if (event.ok && event.name === "add_to_cart") sound("add");
          setCalls((all) => [...all.slice(0, -1),
            { ...all[all.length - 1], ok: event.ok, result: event.result }]);
        } else if (event.type === "cart") {
          setCart(event.cart);
        } else if (event.type === "notice") {
          // Notices go above the reply they belong to.
          const notice = message("notice", event.text);
          setMessages((all) => {
            const at = all.findIndex((m) => m.key === reply.key);
            return [...all.slice(0, at), notice, ...all.slice(at)];
          });
        } else if (event.type === "reply") {
          show(event.text);
          sound("reply");
          if (aloud) speak(event.text, voiceOf(language));
        } else if (event.type === "done") {
          setConfirm(event.awaiting_confirmation);
          if (event.awaiting_confirmation) sound("bill"); // it waits in the corner
        }
      });
      await onProfileChange();
    } catch (failure) {
      show(failure.message);
    }
    setBusy(false);
    watchOrders();
  }

  function send(event) {
    event.preventDefault();
    if (!text.trim() || busy) return;
    setText("");
    say(text.trim());
  }

  return (
    <main className="app" hidden={hidden}>
      <section className="chat">
        <div className="messages" aria-live="polite" ref={list}>
          {!messages.length && (
            <div className="empty">
              <Face />
              <h1>What are you hungry for?</h1>
              <div className="prompts">
                {PROMPTS.map((prompt) => (
                  <button key={prompt} type="button" className="quiet" disabled={busy}
                          onClick={() => say(prompt)}>
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m) => (m.who === "genie" && !m.text
            ? (
              <div key={m.key} className="genie waiting">
                <span><Face small />{doing}…</span>
                <Skeleton rows={2} label={doing} />
              </div>
            )
            : <div key={m.key} className={m.who}>{m.text}</div>))}
        </div>
        <div className="voice">
          <button type="button" className="quiet only-phone" aria-pressed={details}
                  onClick={() => setDetails(!details)}>Details</button>
          <select aria-label="Reply language" value={language}
                  onChange={(e) => { setLanguage(e.target.value); localStorage.setItem("language", e.target.value); }}>
            {LANGUAGES.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
          </select>
          <button type="button" className="quiet" aria-pressed={aloud}
                  onClick={() => { setAloud(!aloud); window.speechSynthesis?.cancel(); }}>
            {aloud ? "Reading aloud" : "Read aloud"}
          </button>
        </div>
        <form className="send" onSubmit={send}>
          {dictation.supported && (
            <button type="button" className="quiet" aria-pressed={dictation.listening} disabled={busy}
                    onClick={dictation.toggle}>{dictation.listening ? "Stop" : "Speak"}</button>
          )}
          <input value={text} onChange={(e) => setText(e.target.value)} aria-label="Message"
                 autoComplete="off" maxLength={1000} disabled={busy}
                 placeholder="Ask for a dish, a budget or a delivery time" />
          <button className="primary" disabled={busy}>Send</button>
        </form>
      </section>
      <aside data-open={details}>
        {order && <OrderRoute order={order} />}
        <section>
          <h2>Cart</h2>
          <Cart cart={cart} />
        </section>
        <section>
          <h2>Tool calls</h2>
          <ToolTrace calls={calls} />
        </section>
      </aside>
      {confirm && !book && cart?.items?.length > 0 && (
        <BillDock total={cart.total} disabled={busy} onOpen={() => setBook(true)} />
      )}
      {book && (
        <BillBook cart={cart} said={messages.findLast((m) => m.who === "genie")?.text}
                  onYes={() => say("yes")} onNo={() => say("no")} onClose={() => setBook(false)} />
      )}
    </main>
  );
}
