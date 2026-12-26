// Scroll past the top or bottom of a page and it gives a little, then springs back.
const PAGES = ".sheet, .messages";
const MOST = 60; // pixels

export function rubberBand() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return () => {};
  let box = null;
  let pulled = 0; // how hard you have pushed past the edge
  let timer = 0;
  let touchY = null;

  function release() {
    if (!box) return;
    box.classList.remove("pulling"); // the spring comes back with a transition
    box.style.removeProperty("--band");
    box = null;
    pulled = 0;
  }

  // `push` is above 0 when pushing past the bottom.
  function stretch(target, push) {
    const page = target.closest?.(PAGES);
    if (!page) return;
    const atTop = page.scrollTop <= 0;
    const atBottom = page.scrollTop + page.clientHeight >= page.scrollHeight - 1;
    if (!((push < 0 && atTop) || (push > 0 && atBottom))) return release();
    if (box !== page) release();
    box = page;
    pulled = Math.max(-600, Math.min(600, pulled + push));
    box.classList.add("pulling");
    const give = -Math.sign(pulled) * MOST * (1 - Math.exp(-Math.abs(pulled) / 300));
    box.style.setProperty("--band", `${give}px`);
  }

  const wheel = (event) => {
    stretch(event.target, event.deltaY);
    clearTimeout(timer);
    timer = setTimeout(release, 120); // the wheel has stopped
  };
  const start = (event) => { touchY = event.touches[0].clientY; };
  const move = (event) => {
    const y = event.touches[0].clientY;
    if (touchY !== null) stretch(event.target, (touchY - y) * 3);
    touchY = y;
  };
  const end = () => { touchY = null; release(); };

  const listeners = [["wheel", wheel], ["touchstart", start], ["touchmove", move], ["touchend", end],
    ["touchcancel", end]];
  listeners.forEach(([name, run]) => addEventListener(name, run, { passive: true }));
  return () => {
    clearTimeout(timer);
    listeners.forEach(([name, run]) => removeEventListener(name, run));
  };
}
