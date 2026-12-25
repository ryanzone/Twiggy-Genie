// Change how you eat, what you spend and where you are.
import { useEffect, useRef, useState } from "react";
import { api } from "../api";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function Preferences({ profile, onSaved, onClose }) {
  const dialog = useRef(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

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
      budget: Number(form.budget) || null,
    };
    // A typed address wins; otherwise a new city brings its own.
    if (form.address.trim() && form.address !== profile.address) changes.address = form.address;
    try {
      await api("/api/profile", { method: "PATCH", body: JSON.stringify(changes) });
      await onSaved();
      onClose();
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  return (
    <dialog ref={dialog} className="prefs" aria-label="Preferences" onClose={onClose}>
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
        <label>Budget per order (₹)
          <input name="budget" type="number" min="1" defaultValue={profile.budget ?? ""} placeholder="No limit" />
        </label>
        <label>Location
          <select name="city" defaultValue={profile.city}>
            {CITIES.map((city) => <option key={city}>{city}</option>)}
          </select>
        </label>
        <label>Delivery address <input name="address" defaultValue={profile.address} maxLength={300} /></label>
        <p className="error" role="alert">{error}</p>
        <div className="buy">
          <button type="button" className="quiet" onClick={onClose}>Cancel</button>
          <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
        </div>
      </form>
    </dialog>
  );
}
