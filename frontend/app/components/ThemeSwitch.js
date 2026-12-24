// Light, system or dark. A click spreads the new colours like ink.
import { useEffect, useState } from "react";

const CHOICES = [
  ["light", "Light", "M12 8a4 4 0 1 0 0 8a4 4 0 0 0 0-8M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19"],
  ["system", "Same as system", "M3 4h18v12H3zM8 20h8M12 16v4"],
  ["dark", "Dark", "M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"],
];

const darkSystem = () => window.matchMedia("(prefers-color-scheme: dark)");
const resolve = (choice) => (choice === "system" ? (darkSystem().matches ? "dark" : "light") : choice);

// A slightly uneven circle: a few soft waves, so it spreads like ink and not like a compass.
const EDGE = Array.from({ length: 180 }, (_, i) => {
  const angle = (i / 180) * Math.PI * 2;
  return 1 + 0.06 * Math.sin(3 * angle + 1) + 0.035 * Math.sin(7 * angle + 2) + 0.015 * Math.sin(13 * angle);
});

function blot(x, y, radius) {
  const points = EDGE.map((wobble, i) => {
    const angle = (i / EDGE.length) * Math.PI * 2;
    const reach = radius * wobble;
    return `${x + reach * Math.cos(angle)}px ${y + reach * Math.sin(angle)}px`;
  });
  return `polygon(${points.join(",")})`;
}

// Change the colours. Going dark, ink floods out from (x, y); going light, it drains back.
function paint(theme, x, y) {
  const root = document.documentElement;
  if (root.dataset.theme === theme) return;
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!document.startViewTransition || calm) {
    root.dataset.theme = theme;
    return;
  }
  const toDark = theme === "dark";
  root.dataset.ink = toDark ? "flood" : "drain";
  const transition = document.startViewTransition(() => { root.dataset.theme = theme; });
  let spread;
  transition.ready.then(() => {
    // Far enough to cover the farthest corner even at the edge's dips.
    const far = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) / 0.89;
    const frames = [blot(x, y, 0), blot(x, y, far)];
    spread = root.animate(
      { clipPath: toDark ? frames : frames.reverse() },
      { duration: 800, easing: "cubic-bezier(.65, 0, .35, 1)", fill: "both",
        pseudoElement: toDark ? "::view-transition-new(root)" : "::view-transition-old(root)" },
    );
  }).catch(() => {});
  transition.finished.finally(() => {
    spread?.cancel(); // left in place, it would hide part of the next switch
    delete root.dataset.ink;
  });
}

export default function ThemeSwitch() {
  const [choice, setChoice] = useState("system");

  useEffect(() => {
    setChoice(localStorage.getItem("theme") || "system");
  }, []);

  // On "system", follow the computer when it changes.
  useEffect(() => {
    if (choice !== "system") return;
    const query = darkSystem();
    const follow = () => paint(resolve("system"), innerWidth, 0);
    query.addEventListener("change", follow);
    return () => query.removeEventListener("change", follow);
  }, [choice]);

  function pick(next, event) {
    const box = event.currentTarget.getBoundingClientRect();
    localStorage.setItem("theme", next);
    setChoice(next);
    paint(resolve(next), box.x + box.width / 2, box.y + box.height / 2);
  }

  return (
    <div className="theme" role="group" aria-label="Colour theme">
      {CHOICES.map(([key, label, path]) => (
        <button key={key} type="button" title={label} aria-label={label} aria-pressed={choice === key}
                onClick={(event) => pick(key, event)}>
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor"
               strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d={path} />
          </svg>
        </button>
      ))}
    </div>
  );
}
