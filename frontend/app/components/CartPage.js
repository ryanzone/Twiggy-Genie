// The cart on its own page, with checkout.
import { useState } from "react";
import { api } from "../api";
import BillBook from "./BillBook";
import BillDock from "./BillDock";
import Skeleton from "./Skeleton";
import { showCheck } from "./check";
import { sound } from "./sounds";
import { useData } from "./useData";

export default function CartPage({ onPlaced, onExplore }) {
  const { data: cart, error, loading, reload } = useData("/api/cart");
  const [preview, setPreview] = useState(null); // the server's quote, with its confirmation id
  const [agreed, setAgreed] = useState(false); // large orders need a second yes
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");

  async function run(label, work) {
    setBusy(label);
    setNote("");
    try {
      await work();
    } catch (failure) {
      setNote(failure.message);
    }
    setBusy("");
  }

  const change = (item, quantity) => run("Updating your cart", async () => {
    await api("/api/cart/items", { method: "POST",
      body: JSON.stringify({ dish_id: item.dish_id, quantity, mode: "set" }) });
    await reload();
  });
  const empty = () => run("Emptying your cart", async () => {
    await api("/api/cart", { method: "DELETE" });
    await reload();
  });
  const checkout = () => run("Preparing your bill", async () => {
    setAgreed(false);
    const quote = await (await api("/api/orders/preview", { method: "POST" })).json();
    sound(quote.cart.over_budget ? "warn" : "bill");
    setPreview(quote);
  });

  function yes() {
    const large = preview.cart.needs_extra_confirmation;
    if (large && !agreed) return setAgreed(true);
    const confirmation = preview.confirmation_id;
    setPreview(null);
    run("Sending your order to the restaurant", async () => {
      await api("/api/orders", { method: "POST",
        body: JSON.stringify({ confirmation_id: confirmation, confirm_large_order: large }) });
      sound("placed");
      showCheck("Order placed");
      onPlaced();
    });
  }

  return (
    <div className="sheet narrow">
      <h1>Your cart</h1>
      {loading && <Skeleton rows={4} />}
      {busy && <><p className="muted">{busy}…</p><Skeleton rows={2} label={busy} /></>}
      {(error || note) && <p className="error">{error || note}</p>}
      {cart && !cart.items.length && (
        <>
          <p className="muted">Nothing yet</p>
          <button type="button" className="primary" onClick={onExplore}>Explore restaurants</button>
        </>
      )}
      {cart?.items.length > 0 && (
        <>
          <p className="muted">{cart.restaurant_name}{cart.eta_minutes ? ` · about ${cart.eta_minutes} min` : ""}</p>
          <ul className="rows">
            {cart.items.map((item) => (
              <li key={item.dish_id}>
                <div><strong>{item.name}</strong><span className="muted">₹{item.unit_price} each</span></div>
                <div className="buy">
                  <button type="button" className="quiet" aria-label={`One less ${item.name}`} disabled={!!busy}
                          onClick={() => change(item, item.quantity - 1)}>−</button>
                  <span>{item.quantity}</span>
                  <button type="button" className="quiet" aria-label={`One more ${item.name}`} disabled={!!busy}
                          onClick={() => change(item, item.quantity + 1)}>+</button>
                  <span className="price">₹{item.line_total}</span>
                </div>
              </li>
            ))}
          </ul>
          <p className="total-line"><span>Total</span><span className="price">₹{cart.total}</span></p>
          {cart.warnings.map((warning) => <p key={warning} className="error">{warning}</p>)}
          <div className="buy">
            <button type="button" className="quiet" disabled={!!busy} onClick={empty}>Empty cart</button>
          </div>
        </>
      )}
      {/* The quote is asked for only when the bill is opened, so it cannot go stale in the corner. */}
      {!preview && cart?.items.length > 0 && <BillDock total={cart.total} over={cart.over_budget} disabled={!!busy} onOpen={checkout} />}
      {preview && (
        <BillBook cart={preview.cart} onYes={yes} onNo={() => setPreview(null)} onClose={() => setPreview(null)}
                  said={`Delivering to ${preview.address}.` + (agreed
                    ? `\nThis order is ₹${preview.cart.total}, above ₹2,000. Press Yes once more to place it.` : "")} />
      )}
    </div>
  );
}
