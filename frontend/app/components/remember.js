// The last preferences used on this device, to fill in the sign-in form.
export function remember({ diet, city, allergens, budget }) {
  localStorage.setItem("preferences", JSON.stringify({ diet, city, allergens, budget }));
}

export function remembered() {
  try {
    return JSON.parse(localStorage.getItem("preferences")) ?? {};
  } catch {
    return {};
  }
}
