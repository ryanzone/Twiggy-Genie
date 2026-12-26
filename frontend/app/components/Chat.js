// The chat screen: messages on the left; order, cart and tool calls on the right.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import badge from "../../assets/twiggy-animated.svg";
import { api, readEvents } from "../api";
import BillBook from "./BillBook";
import BillDock from "./BillDock";
import { showCheck } from "./check";
import Cart from "./Cart";
import Choices from "./Choices";
import { Mic, ReadAloud, Shuffle, Sliders, Stop } from "./Icons";
import { LANGUAGES, voiceOf } from "./languages";
import Skeleton from "./Skeleton";
import { sound } from "./sounds";
import { suggestions } from "./suggestions";
import { hasVoice, readChoices, speak, useDictation } from "./voice";
import OrderRoute from "./OrderRoute";
import ToolTrace from "./ToolTrace";
import { useOrderTracking } from "./useOrderTracking";

// What Genie is doing, in words.
const DOING = {
  search_restaurants: "Looking for restaurants", get_menu: "Reading the menu",
  add_to_cart: "Adding to your cart", view_cart: "Checking your cart",
  preview_order: "Writing your bill", place_order: "Sending your order to the restaurant",
  track_order: "Checking on your order", cancel_order: "Cancelling your order",
};

export default function Chat({ hidden, profile, onProfileChange, onPreferences }) {
  const [shuffles, setShuffles] = useState(0);
  const [now, setNow] = useState(null); // meal time, weather and busy hours
  // New ideas when you shuffle or change your preferences, not on every redraw.
  const prompts = useMemo(
    () => suggestions(profile, new Date().getHours(), now?.weather?.feel),
    [profile.diet, profile.budget, profile.allergens.join(), shuffles, now?.weather?.feel]);
  const [doing, setDoing] = useState("");
  const [options, setOptions] = useState([]); // dishes shown as buttons
  const [clash, setClash] = useState(null); // a dish waiting for "empty my cart first"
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
  const [hasUsual, setHasUsual] = useState(false); // is there a past order to repeat?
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

  useEffect(() => {
    if (!hidden) api("/api/conditions").then((r) => r.json()).then(setNow).catch(() => {});
  }, [hidden, profile.city]);

  // Also runs when you come back: the cart may have changed on another page.
  useEffect(() => {
    if (hidden) return;
    api("/api/cart").then((r) => r.json()).then(setCart).catch(() => {});
    api("/api/orders").then((r) => r.json())
      .then((past) => setHasUsual(past.some((o) => o.status !== "CANCELLED"))).catch(() => {});
    watchOrders();
  }, [hidden, watchOrders]);

  useEffect(() => {
    const saved = localStorage.getItem("language");
    setLanguage(LANGUAGES.some(([code]) => code === saved) ? saved : "en");
  }, []);

  const dictation = useDictation(voiceOf(language), language, setText, announce);

  // Keep the newest message in view.
  useEffect(() => {
    list.current.scrollTop = list.current.scrollHeight;
  }, [messages, options, clash, order?.status]);

  // `extra` carries a tapped dish, or the yes to swapping the cart.
  async function say(said, extra) {
    const mine = message("me", said);
    const reply = message("genie", ""); // empty until words arrive: shows the loading bars
    setMessages((all) => [...all, mine, reply]);
    setConfirm(false);
    setBook(false);
    setOptions([]);
    setClash(null);
    sound("send");
    setBusy(true);
    setDoing("Thinking");
    const show = (body) => setMessages((all) =>
      all.map((m) => (m.key === reply.key ? { ...m, text: body } : m)));
    let streamed = "";
    let offered = ""; // the dish buttons in words, for reading aloud
    try {
      const response = await api("/api/chat", {
        method: "POST", body: JSON.stringify({ message: said, language, ...extra }),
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
          if (event.ok && event.name === "place_order") {
            sound("placed");
            showCheck("Order placed");
          }
          if (event.ok && event.name === "add_to_cart") sound("add");
          setCalls((all) => [...all.slice(0, -1),
            { ...all[all.length - 1], ok: event.ok, result: event.result }]);
        } else if (event.type === "replace_cart") {
          setClash({ label: said, body: event.body });
        } else if (event.type === "options") {
          setOptions(event.options);
          offered = readChoices(event.options);
        } else if (event.type === "cart") {
          if (event.cart.over_budget) sound("warn");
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
          if (aloud) speak(event.text, voiceOf(language), offered, language !== "en");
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

  const inCart = cart?.items.length > 0;
  const side = inCart || calls.length > 0; // is there anything for the side panel?

  return (
    <main className={side ? "app with-side" : "app"} hidden={hidden}>
      <section className="chat">
        <div className="messages" aria-live="polite" ref={list}>
          {!messages.length && (
            <div className="empty">
              <img className="hello-badge" src={badge.src} alt="" width="128" height="128" />
              <h1>What are you hungry for?</h1>
              {now && (
                <p className="muted now">
                  {now.meal[0].toUpperCase() + now.meal.slice(1)} time
                  {now.weather && ` · ${now.weather.degrees}°C, ${now.weather.feel} in ${profile.city}`}
                  {now.busy && " · busy hour, delivery may take longer"}
                </p>
              )}
              <div className="prompts">
                {hasUsual && (
                  <button type="button" className="primary" disabled={busy}
                          onClick={() => say("Order my usual")}>My usual</button>
                )}
                {prompts.map(({ label, ask }, i) => (
                  <button key={`${shuffles}-${ask}`} style={{ "--i": i }} type="button" className="quiet deal" disabled={busy} title={ask}
                          onClick={() => say(ask)}>
                    {label}
                  </button>
                ))}
                <button type="button" className="quiet shuffle" data-sound="shuffle" onClick={() => setShuffles(shuffles + 1)}>
                  <span key={shuffles} className={shuffles ? "spin" : undefined}><Shuffle /></span> Shuffle
                </button>
              </div>
            </div>
          )}
          {messages.map((m) => (m.who === "genie" && !m.text
            ? (
              <div key={m.key} className="genie waiting">
                <span><img className="hello-badge small" src={badge.src} alt="" width="32" height="32" />{doing}…</span>
                <Skeleton rows={2} label={doing} />
              </div>
            )
            : <div key={m.key} className={m.who}>{m.text}</div>))}
          <Choices options={options} disabled={busy} onPick={(dish, quantity) =>
            say(`${quantity} × ${dish.name}`, { choice: { dish_id: dish.dish_id, quantity } })} />
          {clash && (
            <div className="buy">
              <button type="button" className="primary" disabled={busy}
                      onClick={() => say(clash.label, clash.body)}>Empty it and add</button>
              <button type="button" className="quiet" onClick={() => setClash(null)}>Keep my cart</button>
            </div>
          )}
          {order && (messages.length > 0 || !["DELIVERED", "CANCELLED"].includes(order.status)) && (
            <OrderRoute order={order} />
          )}
        </div>
        <div className="voice">
          {side && (
            <button type="button" className="quiet only-phone" aria-pressed={details}
                    onClick={() => setDetails(!details)}>Details</button>
          )}
          <button type="button" className="quiet preferences" onClick={onPreferences}>
            <Sliders /> Preferences
          </button>
          <select aria-label="Reply language" value={language}
                  onChange={(e) => { setLanguage(e.target.value); localStorage.setItem("language", e.target.value); }}>
            {LANGUAGES.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
          </select>
          <button type="button" className="quiet icon" aria-pressed={aloud} aria-label="Read replies aloud"
                  title={aloud ? "Reading replies aloud" : "Read replies aloud"}
                  onClick={() => {
                    window.speechSynthesis?.cancel();
                    setAloud(!aloud);
                    if (!aloud && !hasVoice(voiceOf(language))) {
                      announce("This device has no voice for that language, so reading aloud may not work.");
                    }
                  }}>
            <ReadAloud />
          </button>
        </div>
        <form className="send" onSubmit={send}>
          {dictation.supported && (
            <button type="button" className="quiet mic" aria-pressed={dictation.listening} disabled={busy || dictation.busy}
                    aria-label={dictation.listening ? "Stop listening" : "Speak your order"}
                    title={dictation.listening ? "Stop listening" : "Speak your order"}
                    onClick={dictation.toggle}>{dictation.listening ? <Stop /> : <Mic />}</button>
          )}
          <input value={text} onChange={(e) => setText(e.target.value)} aria-label="Message"
                 autoComplete="off" maxLength={1000} disabled={busy}
                 placeholder={dictation.listening ? "Listening… press stop when done"
                   : dictation.busy ? "Writing down what you said…" : "Ask for a dish, a budget or a delivery time"} />
          <button className="primary" data-sound="none" disabled={busy}>Send</button>
        </form>
      </section>
      {side && (
        <aside data-open={details}>
          {inCart && (
            <section>
              <h2>Cart</h2>
              <Cart cart={cart} />
            </section>
          )}
          {calls.length > 0 && (
            <section>
              <h2>What Genie did</h2>
              <ToolTrace calls={calls} />
            </section>
          )}
        </aside>
      )}
      {confirm && !book && cart?.items?.length > 0 && (
        <BillDock total={cart.total} over={cart.over_budget} disabled={busy}
                  onOpen={() => { sound(cart.over_budget ? "warn" : "bill"); setBook(true); }} />
      )}
      {book && (
        <BillBook cart={cart} said={messages.findLast((m) => m.who === "genie")?.text}
                  onYes={() => say("yes")} onNo={() => say("no")} onClose={() => setBook(false)} />
      )}
    </main>
  );
}
