"use client"; // this page runs in the browser

import { useCallback, useEffect, useState } from "react";
import darkLogo from "../assets/Twiggy-dark.svg";
import lightLogo from "../assets/Twiggy-light.svg";
import { api, getToken, signOut } from "./api";
import CartPage from "./components/CartPage";
import Chat from "./components/Chat";
import Connect from "./components/Connect";
import Explore from "./components/Explore";
import MenuPage from "./components/MenuPage";
import Orders from "./components/Orders";
import Preferences from "./components/Preferences";
import StartScreen from "./components/StartScreen";
import ThemeSwitch from "./components/ThemeSwitch";

const PAGES = [["genie", "Genie"], ["explore", "Explore"], ["menu", "Menu"],
  ["orders", "Orders"], ["cart", "Cart"], ["connect", "MCP"]];

export default function Home() {
  // null = not logged in
  const [profile, setProfile] = useState(null);
  const [page, setPage] = useState("genie");
  const [restaurant, setRestaurant] = useState(null); // whose menu to show
  const [editing, setEditing] = useState(false);

  const loadProfile = useCallback(
    async () => setProfile(await (await api("/api/profile")).json()),
    [],
  );

  // Already logged in? Go straight to chat.
  useEffect(() => {
    if (getToken()) loadProfile().catch(signOut);
  }, [loadProfile]);

  if (!profile) {
    return (
      <>
        <div className="floating"><ThemeSwitch /></div>
        <StartScreen onSignedIn={loadProfile} />
      </>
    );
  }

  return (
    <div className="shell">
      <header>
        <span className="logo">
          <img className="for-light" src={lightLogo.src} alt="" width="36" height="36" />
          <img className="for-dark" src={darkLogo.src} alt="" width="36" height="36" />
          Twiggy Genie
        </span>
        <nav aria-label="Pages">
          {PAGES.map(([key, label]) => (
            <button key={key} type="button" aria-current={page === key ? "page" : undefined}
                    onClick={() => setPage(key)}>{label}</button>
          ))}
        </nav>
        <button type="button" className="quiet who" onClick={() => setEditing(true)}
                title="Change preferences">{describe(profile)}</button>
        <ThemeSwitch />
        <button type="button" className="quiet" onClick={signOut}>Sign out</button>
      </header>
      {/* The chat stays on the page when hidden, so the conversation is not lost. */}
      <Chat hidden={page !== "genie"} onProfileChange={loadProfile} />
      {page === "explore" && (
        <Explore city={profile.city} onPick={(id) => { setRestaurant(id); setPage("menu"); }} />
      )}
      {page === "menu" && (
        <MenuPage restaurantId={restaurant} budget={profile.budget}
                  onExplore={() => setPage("explore")} onCart={() => setPage("cart")} />
      )}
      {page === "orders" && <Orders />}
      {page === "cart" && <CartPage onPlaced={() => setPage("orders")} onExplore={() => setPage("explore")} />}
      {page === "connect" && <Connect />}
      {editing && <Preferences profile={profile} onSaved={loadProfile} onClose={() => setEditing(false)} />}
    </div>
  );
}

// Diet, allergies, city and budget in one line.
function describe(p) {
  const allergies = p.allergens.length ? `no ${p.allergens.join(", ")}` : "no allergies";
  return `${p.diet} · ${allergies} · ${p.city}` + (p.budget ? ` · ₹${p.budget}` : "");
}
