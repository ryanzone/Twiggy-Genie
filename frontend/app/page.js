"use client"; // this page runs in the browser

import { useCallback, useEffect, useState } from "react";
import darkLogo from "../assets/Twiggy-dark.svg";
import lightLogo from "../assets/Twiggy-light.svg";
import { api, getToken, signOut } from "./api";
import CartPage from "./components/CartPage";
import Chat from "./components/Chat";
import Connect from "./components/Connect";
import Explore from "./components/Explore";
import { Sliders } from "./components/Icons";
import MenuPage from "./components/MenuPage";
import Nav from "./components/Nav";
import Orders from "./components/Orders";
import Preferences from "./components/Preferences";
import { rubberBand } from "./components/rubberBand";
import { remember } from "./components/remember";
import { clickSounds } from "./components/sounds";
import SoundSwitch from "./components/SoundSwitch";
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

  const go = useCallback((next) => setPage(next), []);
  useEffect(() => clickSounds(), []);
  useEffect(() => rubberBand(), []);

  const loadProfile = useCallback(async () => {
    const next = await (await api("/api/profile")).json();
    remember(next); // so the sign-in form starts with the same choices
    setProfile(next);
  }, []);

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
        <Nav pages={PAGES} page={page} onPick={go} />
        {/* The chat page has its own button next to the text box. */}
        {page !== "genie" && (
          <button type="button" className="quiet icon" aria-label="Preferences" title="Preferences"
                  onClick={() => setEditing(true)}><Sliders /></button>
        )}
        <SoundSwitch />
        <ThemeSwitch />
        <button type="button" className="quiet out" onClick={signOut}>Sign out</button>
      </header>
      {/* The chat stays on the page when hidden, so the conversation is not lost. */}
      <Chat hidden={page !== "genie"} profile={profile} onProfileChange={loadProfile}
            onPreferences={() => setEditing(true)} />
      {page === "explore" && (
        <Explore city={profile.city} onPick={(id) => { setRestaurant(id); go("menu"); }} />
      )}
      {page === "menu" && (
        <MenuPage restaurantId={restaurant} budget={profile.budget}
                  onExplore={() => go("explore")} onCart={() => go("cart")} />
      )}
      {page === "orders" && <Orders onReordered={() => go("cart")} />}
      {page === "cart" && <CartPage onPlaced={() => go("orders")} onExplore={() => go("explore")} />}
      {page === "connect" && <Connect />}
      {editing && <Preferences profile={profile} onSaved={loadProfile} onClose={() => setEditing(false)} />}
    </div>
  );
}
