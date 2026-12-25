// Find restaurants in your city.
import { useState } from "react";
import Skeleton from "./Skeleton";
import { useData } from "./useData";

export default function Explore({ city, onPick }) {
  const [typed, setTyped] = useState("");
  const [dish, setDish] = useState("");
  // The city is in the address only so that a new city loads a new list.
  const { data, error, loading } = useData(
    `/api/restaurants?limit=30&city_now=${encodeURIComponent(city)}` +
    (dish ? `&dish=${encodeURIComponent(dish)}` : ""));

  return (
    <div className="sheet">
      <h1>Explore {city}</h1>
      <form className="send" onSubmit={(e) => { e.preventDefault(); setDish(typed.trim()); }}>
        <input value={typed} onChange={(e) => setTyped(e.target.value)} maxLength={80}
               aria-label="Dish name" placeholder="Search a dish, like biryani" />
        <button className="primary">Search</button>
      </form>
      {loading && <Skeleton rows={6} label="Finding restaurants" />}
      {error && <p className="error">{error}</p>}
      {data && !data.length && <p className="muted">No restaurant has that dish here</p>}
      <ul className="cards">
        {data?.map((place) => (
          <li key={place.id}>
            <button type="button" className="quiet card" onClick={() => onPick(place.id)}>
              <strong>{place.name}</strong>
              <span className="muted">{place.cuisine} · ★ {place.rating} · {"₹".repeat(place.price_band)}</span>
              <span className="muted">
                {place.is_open ? `About ${place.eta_minutes} min` : "Closed now"}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
