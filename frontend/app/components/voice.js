// Speech to text and text to speech, using what the browser already has.
import { useCallback, useEffect, useRef, useState } from "react";

// Dictation fills the text box; you still press Send, so nothing is ordered by ear alone.
export function useDictation(lang, onText) {
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const active = useRef(null);

  useEffect(() => {
    setSupported(Boolean(window.SpeechRecognition || window.webkitSpeechRecognition));
    return () => active.current?.abort();
  }, []);

  const toggle = useCallback(() => {
    if (active.current) return active.current.stop();
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new Recognition();
    recognition.lang = lang;
    recognition.interimResults = true;
    recognition.onresult = (event) =>
      onText(Array.from(event.results, (result) => result[0].transcript).join(""));
    recognition.onend = () => { active.current = null; setListening(false); };
    active.current = recognition;
    setListening(true);
    recognition.start();
  }, [lang, onText]);

  return { supported, listening, toggle };
}

export function speak(text, lang) {
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel();
  // A translated message has the English copy underneath; read only the first part.
  const utterance = new SpeechSynthesisUtterance(lang === "en-IN" ? text : text.split("\n\n")[0]);
  utterance.lang = lang;
  speechSynthesis.speak(utterance);
}
