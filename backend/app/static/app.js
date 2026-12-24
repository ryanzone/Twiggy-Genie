// The chat page. All text is inserted with textContent, never as HTML, so nothing
// from a menu or a model can run as code in the browser.
"use strict";

// Short way to find an item on the page.
const $ = (id) => document.getElementById(id);
let token = sessionStorage.getItem("token");

// Put new text on the page, safely.
function add(parent, tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  parent.append(element);
  return element;
}

// Talk to our server, with the login key.
async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401 && token) signOut();
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = Array.isArray(body.detail) ? body.detail[0].msg : body.detail;
    throw new Error(detail || `request failed (${response.status})`);
  }
  return response;
}

// Forget the key and reload.
function signOut() {
  sessionStorage.removeItem("token");
  location.reload();
}

// Show the chat screen.
async function showApp() {
  const profile = await (await api("/api/profile")).json();
  $("start").hidden = true;
  $("app").hidden = false;
  $("signout").hidden = false;
  showProfile(profile);
  showCart(await (await api("/api/cart")).json());
  watchOrders();
}

// Show diet, allergies, city and budget.
function showProfile(p) {
  const allergies = p.allergens.length ? `no ${p.allergens.join(", ")}` : "no allergies";
  $("who").textContent = `${p.diet} · ${allergies} · ${p.city}` +
    (p.budget ? ` · budget ₹${p.budget}` : "");
}

// Log in or start as guest.
async function signIn(path, body) {
  $("start-error").textContent = "";
  try {
    const response = await api(path, { method: "POST", body: JSON.stringify(body) });
    token = (await response.json()).token;
    sessionStorage.setItem("token", token);
    await showApp();
  } catch (error) {
    $("start-error").textContent = error.message;
  }
}

$("demo").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  signIn("/api/eval/token", {
    diet: form.get("diet"),
    city: form.get("city"),
    allergens: form.get("allergens").split(",").map((a) => a.trim()).filter(Boolean),
    budget: Number(form.get("budget")) || null,
  });
});

$("login").addEventListener("submit", (event) => {
  event.preventDefault();
  signIn("/api/auth/login", Object.fromEntries(new FormData(event.target)));
});

// Draw the cart panel.
function showCart(cart) {
  const box = $("cart");
  box.replaceChildren();
  if (!cart.items.length) {
    add(box, "p", "Empty", "muted");
    return;
  }
  add(box, "strong", cart.restaurant_name);
  const list = add(box, "ul", "");
  for (const item of cart.items) {
    add(list, "li", `${item.quantity} × ${item.name} — ₹${item.line_total}`);
  }
  add(box, "p", `Total ₹${cart.total} · about ${cart.eta_minutes} min`);
  for (const warning of cart.warnings) add(box, "p", warning, "error");
}

// Add a tool call to the list.
function addTrace(event) {
  const item = add($("trace"), "li", "");
  const details = add(item, "details", "");
  add(details, "summary", event.name);
  add(details, "pre", JSON.stringify(event.arguments));
  return details;
}

// Reads the server-sent events of one reply. (EventSource cannot send a POST.)
// Read the reply bit by bit.
async function readEvents(response, handle) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const parts = buffer.split("\n\n");
    buffer = parts.pop();
    for (const part of parts) {
      if (part.startsWith("data: ")) handle(JSON.parse(part.slice(6)));
    }
  }
}

// Live tracking: put each new order status into the chat.
const STATUS_TEXT = {
  ACCEPTED: "was accepted by the restaurant", PREPARING: "is being prepared",
  OUT_FOR_DELIVERY: "is out for delivery", DELIVERED: "has been delivered",
  CANCELLED: "was cancelled",
};
const lastStatus = new Map();
let watching = false;

async function watchOrders() {
  if (watching) return;
  watching = true;
  try {
    await readEvents(await api("/api/orders/events"), ({ id, status }) => {
      if (lastStatus.get(id) === status) return;
      lastStatus.set(id, status);
      if (!STATUS_TEXT[status]) return; // "placed" is already said in the chat
      const messages = $("messages");
      add(messages, "div", `Order #${id} ${STATUS_TEXT[status]}.`, "notice");
      messages.scrollTop = messages.scrollHeight;
    });
  } catch {
    // Lost connection: the next message starts watching again.
  }
  watching = false;
}

// Send a message and update the screen.
async function say(message) {
  const messages = $("messages");
  add(messages, "div", message, "me");
  const bubble = add(messages, "div", "…", "genie");
  $("confirm").hidden = true;
  $("text").disabled = true;
  let streamed = "";
  let trace = null;
  try {
    const response = await api("/api/chat", { method: "POST", body: JSON.stringify({ message }) });
    await readEvents(response, (event) => {
      if (event.type === "token") {
        streamed += event.text;
        bubble.textContent = streamed;
      } else if (event.type === "tool_call") {
        streamed = "";
        trace = addTrace(event);
      } else if (event.type === "tool_result") {
        add(trace, "pre", event.result, event.ok ? "" : "error");
      } else if (event.type === "cart") {
        showCart(event.cart);
      } else if (event.type === "notice") {
        messages.insertBefore(add(messages, "div", event.text, "notice"), bubble);
      } else if (event.type === "reply") {
        bubble.textContent = event.text;
      } else if (event.type === "done") {
        $("confirm").hidden = !event.awaiting_confirmation;
      }
      messages.scrollTop = messages.scrollHeight;
    });
    showProfile(await (await api("/api/profile")).json());
  } catch (error) {
    bubble.textContent = error.message;
  }
  $("text").disabled = false;
  $("text").focus();
  watchOrders();
}

$("send").addEventListener("submit", (event) => {
  event.preventDefault();
  const message = $("text").value.trim();
  if (!message) return;
  $("text").value = "";
  say(message);
});

// The Yes and No buttons.
for (const button of $("confirm").querySelectorAll("button")) {
  button.addEventListener("click", () => say(button.dataset.say));
}

$("signout").addEventListener("click", signOut);

// Already logged in? Go straight to chat.
if (token) showApp().catch(signOut);
