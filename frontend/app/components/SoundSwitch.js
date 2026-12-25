// The button that turns sound effects on and off.
import { useEffect, useState } from "react";
import { setSounds, sound, soundsOn } from "./sounds";

export default function SoundSwitch() {
  const [on, setOn] = useState(true);
  useEffect(() => {
    setSounds(soundsOn()); // tell the sound engine what was chosen last time
    setOn(soundsOn());
  }, []);

  function toggle() {
    setSounds(!on);
    setOn(!on);
    if (!on) sound("tap");
  }

  return (
    <button type="button" className="quiet icon" onClick={toggle} aria-pressed={on}
            aria-label="Sound effects" title={on ? "Sound effects on" : "Sound effects off"}>
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8"
           strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M11 5 6 9H3v6h3l5 4z" />
        <path d={on ? "M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" : "m16 9 6 6m0-6-6 6"} />
      </svg>
    </button>
  );
}
