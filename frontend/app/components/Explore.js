// Find restaurants in your city.
import { useState } from "react";
import biryani from "../../assets/cuisine/biryani.svg";
import northIndian from "../../assets/cuisine/north_indian.svg";
import southIndian from "../../assets/cuisine/south_indian.svg";
import chinese from "../../assets/cuisine/chinese.svg";
import streetFood from "../../assets/cuisine/street_food.svg";
import healthy from "../../assets/cuisine/healthy.svg";
import seafood from "../../assets/cuisine/seafood.svg";
import desserts from "../../assets/cuisine/desserts.svg";
import Skeleton from "./Skeleton";
import { useData } from "./useData";

// One colour and one drawing for each cuisine in the data.
const ART = {
  "Biryani": ["#943017", biryani],
  "North Indian": ["#a8481c", northIndian],
  "South Indian": ["#4f4d37", southIndian],
  "Chinese": ["#7c2a16", chinese],
  "Street Food": ["#8a5a00", streetFood],
  "Healthy": ["#5c6b2e", healthy],
  "Seafood": ["#2f5d62", seafood],
  "Desserts": ["#8c2f4b", desserts],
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
          const [colour, picture] = ART[place.cuisine] ?? ART["North Indian"];
          return (
            <li key={place.id} style={{ "--i": Math.min(index, 11) }}>
              <button type="button" className={place.is_open ? "place" : "place closed"}
                      onClick={() => onPick(place.id)}>
                <span className="banner-art" style={{ "--tone": colour }}>
                  <img src={picture.src} alt="" width="88" height="88" />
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
