// Talking to the FastAPI server.
import { sound } from "./components/sounds";

// These are questions for you, not failures.
const WARNINGS = ["other_restaurant", "cart_not_empty", "large_order"];

export const getToken = () => sessionStorage.getItem("token");
export const saveToken = (token) => sessionStorage.setItem("token", token);

// Forget the key and reload.
export function signOut() {
  sessionStorage.removeItem("token");
  location.reload();
}

// Send a request with the login key; turn errors into messages.
export async function api(path, options = {}) {
  const token = getToken();
  const headers = { "Content-Type": "application/json", ...options.headers };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401 && token) signOut();
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = Array.isArray(body.detail) ? body.detail[0].msg : body.detail;
    const error = new Error(detail || `request failed (${response.status})`);
    error.code = body.code;
    sound(WARNINGS.includes(body.code) ? "warn" : "error");
    throw error;
  }
  return response;
}

// Read a streamed reply bit by bit.
export async function readEvents(response, handle) {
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
