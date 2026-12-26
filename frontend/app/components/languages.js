// Reply languages (same codes as backend/app/languages.py) and the voice for each.
export const LANGUAGES = [
  ["en", "English", "en-IN"],
  ["hinglish", "Hinglish", "en-IN"],
  ["tanglish", "Tanglish", "en-IN"],
  ["kanglish", "Kanglish", "en-IN"],
  ["tenglish", "Tenglish", "en-IN"],
  ["minglish", "Minglish", "en-IN"],
];

export const voiceOf = (code) => LANGUAGES.find(([key]) => key === code)?.[2] ?? "en-IN";
