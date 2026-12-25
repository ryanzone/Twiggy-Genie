// One restaurant's menu. Portion buttons show how many your budget covers.
import { useState } from "react";
import { api } from "../api";
import Skeleton from "./Skeleton";
import { sound } from "./sounds";
import { useData } from "./useData";

const MOST_PORTIONS = 4;
// The picture on each card: a leaf, an egg or a drumstick.
const ART = {
  veg: "M5 19c0-9 6-14 15-14 0 9-5 15-14 15M5 20l8-8",
  egg: "M12 3c3.5 0 7 6 7 10.5a7 7 0 0 1-14 0C5 9 8.5 3 12 3z",
  nonveg: "M15 4a5 5 0 0 1 0 10c-2 0-3 0-4 1l-2 2a2 2 0 1 1-2 2 2 2 0 1 1-2-2 2 2 0 0 1 2 0l2-2c1-1 1-2 1-4a5 5 0 0 1 5-7z",
};

export default function MenuPage({ restaurantId, budget, onExplore, onCart }) {
  const { data: menu, error, loading } = useData(
    restaurantId && `/api/restaurants/${restaurantId}/menu`);
  const [portions, setPortions] = useState({});
  const [note, setNote] = useState("");
  const [clash, setClash] = useState(null); // a dish waiting for "empty my cart first"
  const [find, setFind] = useState("");

  async function add(dish, quantity, replace = false) {
    setNote("");
    setClash(null);
    try {
      await api("/api/cart/items", { method: "POST",
        body: JSON.stringify({ dish_id: dish.id, quantity, mode: "set", replace_cart: replace }) });
      setNote(`${quantity} × ${dish.name} is in your cart`);
      sound("add");
    } catch (failure) {
      if (failure.code === "other_restaurant") setClash({ dish, quantity });
      else setNote(failure.message);
    }
  }

  if (!restaurantId) {
    return (
      <div className="sheet">
        <h1>Menu</h1>
        <p className="muted">Pick a restaurant first</p>
        <button type="button" className="primary" onClick={onExplore}>Explore restaurants</button>
      </div>
    );
  }

  const dishes = menu?.dishes.filter((d) => d.name.toLowerCase().includes(find.toLowerCase()));

  return (
    <div className="sheet">
      <h1>{menu ? menu.name : "Menu"}</h1>
      {loading && <Skeleton rows={8} label="Opening the menu" />}
      {error && <p className="error">{error}</p>}
      {menu && (
        <input value={find} onChange={(e) => setFind(e.target.value)} aria-label="Search this menu"
               placeholder="Search this menu" />
      )}
      {clash && (
        <p className="banner">
          Your cart has dishes from another restaurant
          <button type="button" className="primary" onClick={() => add(clash.dish, clash.quantity, true)}>
            Empty it and add
          </button>
        </p>
      )}
      {note && <p className="banner" role="status">{note}
        <button type="button" className="quiet" onClick={onCart}>See cart</button></p>}
      {/* One long card for each dish. Green means you can order it, red means you cannot. */}
      <ul className="carte">
        {dishes?.map((dish) => {
          const fits = budget ? Math.floor(budget / dish.price) : MOST_PORTIONS;
          const most = Math.max(1, Math.min(fits, MOST_PORTIONS));
          const chosen = Math.min(portions[dish.id] ?? 1, most);
          return (
            <li key={dish.id} data-open={!dish.blocked_reason} data-type={dish.veg_type}>
              <span className="tile">
                <svg viewBox="0 0 24 24" width="40" height="40" fill="none" stroke="currentColor" strokeWidth="1.3"
                     strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d={ART[dish.veg_type]} />
                </svg>
              </span>
              <div className="about">
                <strong>{dish.name}</strong>
                <span className="muted">
                  {dish.veg_type} · spice {dish.spice_level}/5 · about {dish.eta_minutes} min
                  {budget && !dish.blocked_reason
                    ? ` · ${fits ? `₹${budget} covers ${fits}` : "over your budget"}` : ""}
                </span>
                <span className="state">{dish.blocked_reason ?? "Available"}</span>
              </div>
              <div className="pick">
                <span className="price">₹{dish.price * chosen}</span>
                {!dish.blocked_reason && (
                  <>
                    <div className="portions" role="group" aria-label={`Portions of ${dish.name}`}>
                      {Array.from({ length: most }, (_, i) => i + 1).map((n) => (
                        <button key={n} type="button" aria-pressed={chosen === n}
                                onClick={() => setPortions({ ...portions, [dish.id]: n })}>{n}</button>
                      ))}
                    </div>
                    <button type="button" className="primary" aria-label={`Add ${dish.name}`}
                            onClick={() => add(dish, chosen)}>Add</button>
                  </>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
