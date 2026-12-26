// The checkout book: the cover swings open on the bill, and you say yes or no.
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import Cart from "./Cart";
import { paintBill } from "./covers";
import { drop } from "./drop";

// three.js is only downloaded when a cover is needed.
const Cover3D = dynamic(() => import("./Cover3D"), { ssr: false });

export default function BillBook({ cart, said, onYes, onNo, onClose }) {
  const dialog = useRef(null);
  const later = useRef(null);
  const page = useRef(null);
  const [ready, setReady] = useState(false);
  const [open, setOpen] = useState(false);
  const [accepted, setAccepted] = useState(false); // agreed to go over budget

  // Slide the bill and its cover down and out of sight, then do what was asked.
  async function leave(then) {
    await drop(...dialog.current.children);
    then();
  }

  function yes() {
    if (cart.over_budget && !accepted) return setAccepted(true);
    onYes();
  }

  // showModal keeps the keyboard inside the book and lets Escape close it.
  useEffect(() => {
    dialog.current.showModal();
  }, []);

  // Once the page is visible: put the focus where a stray Enter cannot order, then open.
  useEffect(() => {
    if (!ready) return;
    later.current.focus();
    const wait = setTimeout(() => setOpen(true), 250);
    return () => clearTimeout(wait);
  }, [ready]);

  return (
    <dialog ref={dialog} className="book" aria-label="Your bill" onClose={onClose}
            onCancel={(event) => { event.preventDefault(); leave(onClose); }}>
      <div ref={page} className="page" style={{ visibility: ready ? "visible" : "hidden" }}>
        {cart.over_budget && (
          <p className="warning" role="alert">
            This is ₹{cart.total - cart.budget} over your ₹{cart.budget} budget
          </p>
        )}
        <Cart cart={cart} />
        {/* The assistant's own words: address, or the second warning for a large order. */}
        <p className="said">{said}</p>
        <div className="actions">
          <button type="button" className="primary" data-sound={cart.over_budget && !accepted ? "warn" : "tap"} onClick={yes}>
            {!cart.over_budget ? "Yes, place it" : accepted ? "Order anyway" : "Yes, I know"}
          </button>
          <button type="button" className="quiet" onClick={() => leave(onNo)}>No</button>
        </div>
        <button ref={later} type="button" className="back" onClick={() => leave(onClose)}>Keep chatting</button>
      </div>
      <Cover3D page={page} open={open} paint={paintBill} onReady={() => setReady(true)} />
    </dialog>
  );
}
