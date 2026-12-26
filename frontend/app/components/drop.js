// Pull something down until it is out of sight, then carry on.
export async function drop(...elements) {
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (calm) return;
  const moving = elements.filter(Boolean).map((element) => element.animate(
    [{ transform: "translateY(0)", opacity: 1 }, { transform: "translateY(100vh)", opacity: .6 }],
    { duration: 420, easing: "cubic-bezier(.55, 0, .75, .2)", fill: "forwards" },
  ).finished.catch(() => {}));
  // A window that is not being drawn never finishes an animation: do not wait for ever.
  await Promise.race([Promise.all(moving), new Promise((done) => setTimeout(done, 500))]);
}
