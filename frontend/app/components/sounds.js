// Which React Bits sound plays for which moment, and the on/off choice.
import bead from "./sounds/bead";
import bloom from "./sounds/bloom";
import breeze from "./sounds/breeze";
import chime from "./sounds/chime";
import crest from "./sounds/crest";
import dispatch from "./sounds/dispatch";
import leaf from "./sounds/leaf";
import nudge from "./sounds/nudge";
import pebble from "./sounds/pebble";
import { playSound, setSoundMuted } from "./sounds/react-bits-sound";
import ripple from "./sounds/ripple";
import seal from "./sounds/seal";
import shake from "./sounds/shake";
import shuffle from "./sounds/shuffle";
import shrug from "./sounds/shrug";

const SOUNDS = {
  tap: pebble, page: leaf, add: bead, bill: breeze, placed: bloom,
  moved: chime, delivered: crest, no: shrug, send: dispatch, reply: ripple,
  warn: nudge, error: shake, shuffle, saved: seal,
};

// A sound that cannot play must never break the page.
export const sound = (name) => { playSound(SOUNDS[name]).catch(() => {}); };

export const soundsOn = () => localStorage.getItem("sounds") !== "off";

export function setSounds(on) {
  localStorage.setItem("sounds", on ? "on" : "off");
  setSoundMuted(!on);
}

// Every button clicks. One with its own sound names it in data-sound; "none" keeps it quiet.
export function clickSounds() {
  const onClick = (event) => {
    const button = event.target.closest?.("button");
    const name = button?.dataset.sound ?? "tap";
    if (button && !button.disabled && name !== "none") sound(name);
  };
  document.addEventListener("click", onClick, true);
  return () => document.removeEventListener("click", onClick, true);
}
