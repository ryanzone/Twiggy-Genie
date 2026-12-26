// The starter questions on the chat screen. They follow your preferences and the clock.
const MEALS = [ // [from this hour, the meal, dishes that suit it]
  [0, "late-night", ["desserts", "rolls", "fried rice", "noodles"]],
  [5, "breakfast", ["idli", "dosa", "upma", "paratha", "vada"]],
  [11, "lunch", ["thali", "biryani", "rice", "dal", "curry"]],
  [16, "snack", ["chaat", "vada pav", "pav bhaji", "pani puri", "salad"]],
  [19, "dinner", ["biryani", "paneer", "noodles", "khichdi", "manchurian"]],
  [23, "late-night", ["desserts", "rolls", "fried rice", "noodles"]],
];
const NONVEG = ["chicken", "fish", "prawn", "mutton"];
const ANY_TIME = ["South Indian", "North Indian", "Chinese", "street food", "healthy", "seafood", "desserts"];
const DIETS = { veg: "veg ", jain: "Jain ", eggetarian: "", nonveg: "" };

// A random few, in a random order.
const pick = (list, count) => [...list].sort(() => Math.random() - 0.5).slice(0, count);

const WEATHER = { rain: ["idli", "dosa", "noodles", "pav bhaji"], hot: ["salad", "fruit custard", "rasmalai"] };

export function suggestions(profile, hour, feel) {
  const [, meal, dishes] = MEALS.findLast(([from]) => hour >= from);
  const diet = DIETS[profile.diet] ?? "";
  const extra = profile.diet === "nonveg" ? NONVEG : profile.diet === "eggetarian" ? ["egg"] : [];
  const meaty = ["veg", "jain"].includes(profile.diet) ? ["seafood"] : [];
  const money = profile.budget ? ` under ₹${profile.budget}` : "";
  const without = profile.allergens.length ? `, no ${profile.allergens.join(" or ")}` : "";
  const [first, second] = pick([...dishes, ...extra], 2);
  const [cuisine] = pick(ANY_TIME.filter((c) => !meaty.includes(c)), 1);
  const Capital = (text) => text[0].toUpperCase() + text.slice(1);
  const when = meal === "snack" ? "a snack" : meal;
  // `label` is what the button says; `ask` is the full question Genie gets.
  const [forWeather] = pick(WEATHER[feel] ?? [], 1);
  const chips = [
    { label: `${Capital(first)} for ${when}`, ask: `Suggest 3 ${diet}${first} dishes for ${when}${money}${without}` },
    { label: `${Capital(cuisine)}${money}`, ask: `Recommend 3 ${diet}${cuisine} dishes${money}${without}` },
    { label: `${Capital(second)} in 30 minutes`, ask: `What should I eat? 3 ${diet}${second} ideas within 30 minutes${without}` },
  ];
  if (forWeather) {
    const why = feel === "rain" ? "a rainy day" : "a hot day";
    chips[1] = { label: `${Capital(forWeather)} for ${why}`,
                 ask: `Suggest 3 ${diet}${forWeather} dishes for ${why}${money}${without}` };
  }
  return chips;
}
