// Find restaurants in your city.
import { useState } from "react";
import Skeleton from "./Skeleton";
import { useData } from "./useData";

// One simple line drawing and one colour for each cuisine in the data.
const ART = {
  "Biryani": ["#943017", "M4 12h16a8 8 0 0 1-16 0zM8 8c0-2 2-2 2-4M13 8c0-2 2-2 2-4"],
  "North Indian": ["#a8481c", "M4 10h16v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM2 10h20M9 6h6"],
  "South Indian": ["#4f4d37", "M3 19h18L12 5zM8 19l4-7 4 7"],
  "Chinese": ["#7c2a16", "M4 12h16a8 8 0 0 1-16 0zM6 9l13-6M8 10l13-4"],
  "Street Food": ["#8a5a00", "M5 9h14l-7 12zM6 9a6 6 0 0 1 12 0"],
  "Healthy": ["#5c6b2e", "M5 19c0-9 6-14 15-14 0 9-5 15-14 15M5 20l8-8"],
  "Seafood": ["#2f5d62", "M3 12c3-5 10-6 14 0-4 6-11 5-14 0zM17 12l4-4v8zM7 11h.01"],
  "Desserts": ["#8c2f4b", "M5 12h14l-2 9H7zM6 12a6 6 0 0 1 12 0M12 6V3"],
};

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
        {data?.map((place, index) => {
          const [colour, drawing] = ART[place.cuisine] ?? ART["North Indian"];
          return (
            <li key={place.id} style={{ "--i": Math.min(index, 11) }}>
              <button type="button" className={place.is_open ? "place" : "place closed"}
                      onClick={() => onPick(place.id)}>
                <span className="banner-art" style={{ background: colour }}>
                  <svg viewBox="0 0 24 24" width="56" height="56" fill="none" stroke="currentColor"
                       strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d={drawing} />
                  </svg>
                  <span className="rating">★ {place.rating}</span>
                </span>
                <span className="about">
                  <strong>{place.name}</strong>
                  <span className="muted">{place.cuisine} · {"₹".repeat(place.price_band)}</span>
                  <span className="time">{place.is_open ? `${place.eta_minutes} min` : "Closed now"}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
