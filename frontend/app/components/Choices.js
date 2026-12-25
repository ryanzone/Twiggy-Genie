// Dishes to tap, so you can order without typing.
import { useState } from "react";

export default function Choices({ options, disabled, onPick }) {
  const [quantities, setQuantities] = useState({}); // dish id -> how many
  if (!options.length) return null;
  return (
    <ul className="choices">
      {options.map((dish) => {
        const count = Math.min(quantities[dish.dish_id] ?? 1, dish.max_quantity);
        return (
          <li key={dish.dish_id}>
            <strong>{dish.name}</strong>
            <span className="muted">{dish.restaurant} · {dish.eta_minutes} min</span>
            <span className={dish.over_budget ? "error" : "muted"}>
              {dish.over_budget ? "Over your budget" : `Up to ${dish.max_quantity} in your budget`}
            </span>
            <div className="portions" role="group" aria-label={`How many ${dish.name}`}>
              {Array.from({ length: dish.max_quantity }, (_, i) => i + 1).map((n) => (
                <button key={n} type="button" aria-pressed={count === n}
                        onClick={() => setQuantities({ ...quantities, [dish.dish_id]: n })}>{n}</button>
              ))}
            </div>
            <button type="button" className="primary" disabled={disabled} onClick={() => onPick(dish, count)}>
              Add · ₹{dish.price * count}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
