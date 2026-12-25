// First screen: a menu card. A 3D menu lies on the table; open it to sign in.
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import { api, saveToken } from "../api";
import { paintMenu } from "./covers";
import { remembered } from "./remember";

// three.js is only downloaded when a cover is needed.
const Cover3D = dynamic(() => import("./Cover3D"), { ssr: false });

const MODES = { guest: "Guest", signup: "Sign up", login: "Log in" };
const PATHS = { guest: "/api/eval/token", signup: "/api/auth/signup", login: "/api/auth/login" };
const BUTTONS = { guest: "Start as a new guest", signup: "Create account", login: "Log in" };
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const NO_LIMIT = 2050; // the far end of the budget slider

export default function StartScreen({ onSignedIn }) {
  const [open, setOpen] = useState(false); // is the cover open?
  const [ready, setReady] = useState(false); // has the cover been drawn?
  const page = useRef(null);
  const [mode, setMode] = useState("guest");
  // The choices you saved last time. This screen is only drawn in the browser after this runs.
  const [saved, setSaved] = useState({});
  const [budget, setBudget] = useState(500);
  useEffect(() => {
    const last = remembered();
    setSaved(last);
    if ("budget" in last) setBudget(last.budget ?? NO_LIMIT);
  }, []);
  const [error, setError] = useState("");
  const openButton = useRef(null);
  const closeButton = useRef(null);
  const flipped = useRef(false);

  // Keep keyboard users on the part that is showing.
  useEffect(() => {
    if (!open && !flipped.current) return;
    flipped.current = true;
    (open ? closeButton : openButton).current.focus({ preventScroll: true });
  }, [open]);

  async function submit(event) {
    event.preventDefault();
    setError("");
    const body = Object.fromEntries(new FormData(event.target));
    if (mode !== "login") {
      // "peanut, dairy" becomes a list; the end of the slider means no budget.
      body.allergens = body.allergens.split(",").map((a) => a.trim()).filter(Boolean);
      body.budget = budget === NO_LIMIT ? null : budget;
    }
    try {
      const response = await api(PATHS[mode], { method: "POST", body: JSON.stringify(body) });
      saveToken((await response.json()).token);
      await onSignedIn();
    } catch (failure) {
      setError(failure.message);
    }
  }

  return (
    <main className="start table">
      <div className="menu">
        {/* The words are drawn on the 3D cover; these are for screen readers and clicks. */}
        {!open && (
          <>
            <h1 className="hidden-text">Food that fits your diet, allergies and budget</h1>
            <button ref={openButton} type="button" className="open-menu" aria-label="Open the menu"
                    onClick={() => setOpen(true)} />
          </>
        )}
        <section ref={page} className="face" inert={!open} style={{ visibility: ready ? "visible" : "hidden" }}>
          <div className="tabs">
            {Object.entries(MODES).map(([key, label]) => (
              <button key={key} type="button" aria-pressed={mode === key}
                      onClick={() => { setMode(key); setError(""); }}>
                {label}
              </button>
            ))}
          </div>
          <form onSubmit={submit}>
            {mode !== "guest" && (
              <>
                <label>Email <input name="email" type="email" required /></label>
                <label>Password <input name="password" type="password" required /></label>
              </>
            )}
            {mode !== "login" && (
              <>
                <div className="pair">
                  <label>Diet
                    <select name="diet" key={saved.diet} defaultValue={saved.diet}>
                      <option value="veg">Vegetarian</option>
                      <option value="jain">Jain</option>
                      <option value="eggetarian">Eggetarian</option>
                      <option value="nonveg">Non-veg</option>
                    </select>
                  </label>
                  <label>City
                    <select name="city" key={saved.city} defaultValue={saved.city}>
                      {CITIES.map((city) => <option key={city}>{city}</option>)}
                    </select>
                  </label>
                </div>
                <label>Allergies <input name="allergens" placeholder="peanut, dairy"
                                         key={saved.allergens?.join()} defaultValue={saved.allergens?.join(", ")} /></label>
                <label className="budget">
                  <span>Budget per order</span>
                  <strong>{budget === NO_LIMIT ? "No limit" : `₹${budget}`}</strong>
                  <input type="range" min="100" max={NO_LIMIT} step="50" value={budget}
                         onChange={(e) => setBudget(Number(e.target.value))} />
                </label>
              </>
            )}
            <button className="primary">{BUTTONS[mode]}</button>
          </form>
          <p className="error" role="alert">{error}</p>
          <button ref={closeButton} type="button" className="back" onClick={() => setOpen(false)}>
            Back to the cover
          </button>
        </section>
        <Cover3D page={page} open={open} paint={paintMenu}
                 onReady={(drawn) => { setReady(true); if (!drawn) setOpen(true); }} />
      </div>
    </main>
  );
}
