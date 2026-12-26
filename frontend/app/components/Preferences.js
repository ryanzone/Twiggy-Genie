// Change how you eat, what you spend and where you are.
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import BudgetSlider, { NO_LIMIT } from "./BudgetSlider";
import { drop } from "./drop";
import { sound } from "./sounds";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function Preferences({ profile, onSaved, onClose }) {
  const dialog = useRef(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [fading, setFading] = useState(false); // the tick is on its way out
  const [budget, setBudget] = useState(profile.budget ?? NO_LIMIT);

  // Slide down out of sight before closing.
  async function leave() {
    dialog.current.classList.add("leaving"); // the dark backdrop fades with it
    await drop(dialog.current);
    onClose();
  }

  useEffect(() => { dialog.current.showModal(); }, []);

  async function save(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const form = Object.fromEntries(new FormData(event.target));
    const changes = {
      diet: form.diet,
      city: form.city,
      allergens: form.allergens.split(",").map((a) => a.trim()).filter(Boolean),
      budget: budget === NO_LIMIT ? null : budget,
    };
    // A typed address wins; otherwise a new city brings its own.
    if (form.address.trim() && form.address !== profile.address) changes.address = form.address;
    try {
      await api("/api/profile", { method: "PATCH", body: JSON.stringify(changes) });
      await onSaved();
      setSaved(true);
      sound("saved");
      await new Promise((done) => setTimeout(done, 900)); // long enough to see the tick
      setFading(true);
      await new Promise((done) => setTimeout(done, 300));
      await leave();
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  return (
    <dialog ref={dialog} className="prefs" aria-label="Preferences" onClose={onClose}
            onCancel={(event) => { event.preventDefault(); leave(); }}>
      {saved && (
        <div className={fading ? "saved leaving" : "saved"} role="status">
          <svg viewBox="0 0 52 52" width="72" height="72" fill="none" aria-hidden="true">
            <circle cx="26" cy="26" r="24" /><path d="M14 27l8 8 16-17" />
          </svg>
          <p>Saved</p>
        </div>
      )}
      <form onSubmit={save}>
        <h1>Preferences</h1>
        <label>Diet
          <select name="diet" defaultValue={profile.diet}>
            <option value="veg">Vegetarian</option>
            <option value="jain">Jain</option>
            <option value="eggetarian">Eggetarian</option>
            <option value="nonveg">Non-veg</option>
          </select>
        </label>
        <label>Allergies <input name="allergens" defaultValue={profile.allergens.join(", ")} /></label>
        <BudgetSlider value={budget} onChange={setBudget} />
        <label>Location
          <select name="city" defaultValue={profile.city}>
            {CITIES.map((city) => <option key={city}>{city}</option>)}
          </select>
        </label>
        <label>Delivery address <input name="address" defaultValue={profile.address} maxLength={300} /></label>
        <p className="error" role="alert">{error}</p>
        <div className="buy">
          <button type="button" className="quiet" onClick={leave}>Cancel</button>
          <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
        </div>
      </form>
    </dialog>
  );
}
