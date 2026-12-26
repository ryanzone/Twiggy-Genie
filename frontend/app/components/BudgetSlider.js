// The budget slider. Drag past either end and it stretches like a rubber band, then springs back.
import { useRef, useState } from "react";

export const NO_LIMIT = 2050; // the far end of the slider
const LOWEST = 100;
const MOST_STRETCH = 40; // pixels

export default function BudgetSlider({ value, onChange }) {
  const [stretch, setStretch] = useState(0); // below 0: pulled left of the start
  const [dragging, setDragging] = useState(false);
  const box = useRef(null);
  const share = Math.min(1, Math.max(0, (value - LOWEST) / (NO_LIMIT - LOWEST)));
  const none = value >= NO_LIMIT;

  function pull(event) {
    if (!dragging) return;
    const { left, right } = box.current.getBoundingClientRect();
    const past = event.clientX < left ? event.clientX - left : Math.max(0, event.clientX - right);
    // The further you pull, the less it gives.
    setStretch(Math.sign(past) * MOST_STRETCH * (1 - Math.exp(-Math.abs(past) / 90)));
  }

  function release() {
    setDragging(false);
    setStretch(0);
  }

  const width = box.current?.offsetWidth || 1;
  return (
    <label className="budget">
      <span>Budget per order</span>
      {/* The key replays the little bump each time the number changes. */}
      <strong key={value}>{none ? "No limit" : `₹${value}`}</strong>
      <span ref={box} className={dragging ? "slider dragging" : "slider"}
            style={{ "--share": share, transformOrigin: stretch < 0 ? "right" : "left",
                     transform: `scale(${1 + Math.abs(stretch) / width}, ${1 - Math.abs(stretch) / 160})` }}>
        <span className="rail"><span className="filled" /></span>
        <span className="knob" />
        <input type="range" min={LOWEST} max={NO_LIMIT} step="50" value={Math.min(value, NO_LIMIT)}
               onChange={(e) => onChange(Number(e.target.value))} onPointerDown={() => setDragging(true)}
               onPointerMove={pull} onPointerUp={release} onPointerCancel={release} />
      </span>
    </label>
  );
}
