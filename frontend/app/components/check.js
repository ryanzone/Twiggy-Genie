// A tick that draws itself in the middle of the screen, then fades away.
export function showCheck(words) {
  const box = document.createElement("div");
  box.className = "checked";
  box.setAttribute("role", "status");
  box.innerHTML = `<div><svg viewBox="0 0 52 52" width="72" height="72" fill="none" aria-hidden="true">
    <circle cx="26" cy="26" r="24"/><path d="M14 27l8 8 16-17"/></svg><p></p></div>`;
  box.querySelector("p").textContent = words;
  document.body.append(box);
  setTimeout(() => box.classList.add("leaving"), 1400);
  setTimeout(() => box.remove(), 1900);
}
