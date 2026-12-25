// Speech to text and text to speech.
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";

const LONGEST = 30000; // stop recording after 30 seconds

// Dictation fills the text box; you still press Send, so nothing is ordered by ear alone.
// The server's Whisper is tried first. If it cannot help, the browser's own recognition is used.
export function useDictation(lang, language, onText, onProblem) {
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false); // waiting for the words
  const active = useRef(null); // whatever is listening now
  const browserOnly = useRef(false); // the server failed once: stop asking it
  const alive = useRef(true);

  const Recognition = () => window.SpeechRecognition || window.webkitSpeechRecognition;
  const canRecord = () => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);

  useEffect(() => {
    alive.current = true;
    setSupported(canRecord() || Boolean(Recognition()));
    return () => {
      alive.current = false;
      active.current?.stop();
    };
  }, []);

  function listenInBrowser() {
    const recognition = new (Recognition())();
    recognition.lang = lang;
    recognition.interimResults = true;
    recognition.onresult = (event) =>
      onText(Array.from(event.results, (result) => result[0].transcript).join(""));
    recognition.onend = () => { active.current = null; setListening(false); };
    active.current = recognition;
    setListening(true);
    recognition.start();
  }

  async function record() {
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      return onProblem("Allow the microphone in your browser to speak your order.");
    }
    const recorder = new MediaRecorder(stream);
    const chunks = [];
    const timer = setTimeout(() => recorder.state === "recording" && recorder.stop(), LONGEST);
    recorder.ondataavailable = (event) => chunks.push(event.data);
    recorder.onstop = async () => {
      clearTimeout(timer);
      stream.getTracks().forEach((track) => track.stop()); // turns the mic light off
      active.current = null;
      setListening(false);
      if (!alive.current) return;
      setBusy(true);
      try {
        const type = recorder.mimeType.split(";")[0];
        const response = await api(`/api/transcribe?language=${language}`, {
          method: "POST", headers: { "Content-Type": type }, body: new Blob(chunks, { type }),
        });
        onText((await response.json()).text);
      } catch (failure) {
        browserOnly.current = Boolean(Recognition());
        onProblem(browserOnly.current
          ? "Using your browser's speech recognition now. Press the mic and say it again."
          : failure.message);
      }
      setBusy(false);
    };
    active.current = recorder;
    setListening(true);
    recorder.start();
  }

  const toggle = useCallback(() => {
    if (active.current) return active.current.stop();
    if (!browserOnly.current && canRecord()) record();
    else listenInBrowser();
  }, [lang, language, onText, onProblem]);

  return { supported, listening, busy, toggle };
}

// `more` is read after the reply, such as the dishes shown as buttons.
export function speak(text, lang, more = "", translated = false) {
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel();
  // A translated message has the English copy underneath; read only the first part.
  const said = translated ? text.split("\n\n")[0] : text;
  const utterance = new SpeechSynthesisUtterance(`${said} ${more}`);
  utterance.lang = lang;
  speechSynthesis.speak(utterance);
}

// Does this device have a voice for the language? Unknown counts as yes.
export function hasVoice(lang) {
  const voices = window.speechSynthesis?.getVoices() ?? [];
  const start = lang.split("-")[0];
  return !voices.length || voices.some((voice) => voice.lang.toLowerCase().startsWith(start));
}

// The dish buttons, said out loud: "1. Idli at Desi Cafe, 92 rupees."
export const readChoices = (options) => options
  .map((dish, i) => `${i + 1}. ${dish.name} at ${dish.restaurant}, ${dish.price} rupees.`)
  .join(" ");
