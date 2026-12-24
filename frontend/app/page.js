"use client"; // this page runs in the browser

import { useCallback, useEffect, useState } from "react";
import { api, getToken, signOut } from "./api";
import Chat from "./components/Chat";
import StartScreen from "./components/StartScreen";
import ThemeSwitch from "./components/ThemeSwitch";

export default function Home() {
  // null = not logged in
  const [profile, setProfile] = useState(null);

  const loadProfile = useCallback(
    async () => setProfile(await (await api("/api/profile")).json()),
    [],
  );

  // Already logged in? Go straight to chat.
  useEffect(() => {
    if (getToken()) loadProfile().catch(signOut);
  }, [loadProfile]);

  return (
    <>
      <header>
        <span className="logo">Twiggy Genie</span>
        <span className="who">{profile && describe(profile)}</span>
        <ThemeSwitch />
        {profile && <button type="button" className="quiet" onClick={signOut}>Sign out</button>}
      </header>
      {profile
        ? <Chat onProfileChange={loadProfile} />
        : <StartScreen onSignedIn={loadProfile} />}
    </>
  );
}

// Diet, allergies, city and budget in one line.
function describe(p) {
  const allergies = p.allergens.length ? `no ${p.allergens.join(", ")}` : "no allergies";
  return `${p.diet} · ${allergies} · ${p.city}` + (p.budget ? ` · budget ₹${p.budget}` : "");
}
