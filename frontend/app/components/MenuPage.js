// One restaurant's menu. Portion buttons show how many your budget covers.
import { useState } from "react";
import { api } from "../api";
import { foodArt } from "./foodArt";
import Skeleton from "./Skeleton";
import { sound } from "./sounds";
import { useData } from "./useData";

const MOST_PORTIONS = 4;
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
        <p className="banner toast">
          Your cart has dishes from another restaurant
          <button type="button" className="primary" onClick={() => add(clash.dish, clash.quantity, true)}>
            Empty it and add
          </button>
        </p>
      )}
      {note && <p key={note} className="banner toast" role="status">{note}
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
                {foodArt(dish.name) && <img src={foodArt(dish.name)} alt="" width="80" height="80" loading="lazy" />}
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
                    <button type="button" className="primary" data-sound="none" aria-label={`Add ${dish.name}`}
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
