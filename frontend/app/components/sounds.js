// Which React Bits sound plays for which moment, and the on/off choice.
import bead from "./sounds/bead";
import bloom from "./sounds/bloom";
import breeze from "./sounds/breeze";
import chime from "./sounds/chime";
import crest from "./sounds/crest";
import dispatch from "./sounds/dispatch";
import glide from "./sounds/glide";
import pebble from "./sounds/pebble";
import { playSound, setSoundMuted } from "./sounds/react-bits-sound";
import ripple from "./sounds/ripple";
import shrug from "./sounds/shrug";

const SOUNDS = {
  tap: pebble, page: glide, add: bead, bill: breeze, placed: bloom,
  moved: chime, delivered: crest, no: shrug, send: dispatch, reply: ripple,
};

// A sound that cannot play must never break the page.
export const sound = (name) => { playSound(SOUNDS[name]).catch(() => {}); };

export const soundsOn = () => localStorage.getItem("sounds") !== "off";

export function setSounds(on) {
  localStorage.setItem("sounds", on ? "on" : "off");
  setSoundMuted(!on);
}
