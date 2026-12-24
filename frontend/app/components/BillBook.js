// The checkout book: the cover swings open on the bill, and you say yes or no.
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import Cart from "./Cart";
import { paintBill } from "./covers";

// three.js is only downloaded when a cover is needed.
const Cover3D = dynamic(() => import("./Cover3D"), { ssr: false });

export default function BillBook({ cart, said, onYes, onNo, onClose }) {
  const dialog = useRef(null);
  const later = useRef(null);
  const page = useRef(null);
  const [ready, setReady] = useState(false);
  const [open, setOpen] = useState(false);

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
    <dialog ref={dialog} className="book" aria-label="Your bill" onClose={onClose}>
      <div ref={page} className="page" style={{ visibility: ready ? "visible" : "hidden" }}>
        <Cart cart={cart} />
        {/* The assistant's own words: address, or the second warning for a large order. */}
        <p className="said">{said}</p>
        <div className="actions">
          <button type="button" className="primary" onClick={onYes}>Yes, place it</button>
          <button type="button" className="quiet" onClick={onNo}>No</button>
        </div>
        <button ref={later} type="button" className="back" onClick={onClose}>Keep chatting</button>
      </div>
      <Cover3D page={page} open={open} paint={paintBill} onReady={() => setReady(true)} />
    </dialog>
  );
}
