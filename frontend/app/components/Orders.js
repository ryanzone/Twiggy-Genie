// Your orders and where each one is.
import { useEffect, useState } from "react";
import { api } from "../api";
import OrderRoute from "./OrderRoute";
import Skeleton from "./Skeleton";
import { useData } from "./useData";

const ON_THE_WAY = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"];

export default function Orders({ onReordered }) {
  const { data: orders, error, loading, reload } = useData("/api/orders");
  const [note, setNote] = useState("");
  const [clash, setClash] = useState(null); // the order waiting for "replace my cart"
  const moving = orders?.some((o) => ON_THE_WAY.includes(o.status));

  // Ask again every few seconds while something is on the way.
  useEffect(() => {
    if (!moving) return;
    const timer = setInterval(reload, 5000);
    return () => clearInterval(timer);
  }, [moving, reload]);

  async function cancel(id) {
    setNote("");
    try {
      await api(`/api/orders/${id}/cancel`, { method: "POST" });
    } catch (failure) {
      setNote(failure.message);
    }
    reload();
  }

  // Fills the cart and opens it. The bill there still needs your yes.
  async function again(id, replace = false) {
    setNote("");
    setClash(null);
    try {
      await api(`/api/orders/${id}/reorder?replace=${replace}`, { method: "POST" });
      onReordered();
    } catch (failure) {
      if (failure.code === "cart_not_empty") setClash(id);
      else setNote(failure.message);
    }
  }

  return (
    <div className="sheet narrow">
      <h1>Orders</h1>
      {loading && <Skeleton rows={6} label="Loading your orders" />}
      {(error || note) && <p className="error">{error || note}</p>}
      {orders && !orders.length && <p className="muted">No orders yet</p>}
      <ul className="deliveries">
        {orders?.map((order) => (
          <li key={order.id}>
            <OrderRoute order={order}>
              <p className="muted">{order.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")}</p>
              {!ON_THE_WAY.includes(order.status) && (clash === order.id
                ? (
                  <div className="buy">
                    <span>Your cart has other dishes</span>
                    <button type="button" className="quiet" onClick={() => again(order.id, true)}>Replace them</button>
                    <button type="button" className="quiet" onClick={() => setClash(null)}>Keep my cart</button>
                  </div>
                )
                : <button type="button" className="quiet" onClick={() => again(order.id)}>Order again</button>
              )}
              {["PLACED", "ACCEPTED"].includes(order.status) && (
                <button type="button" className="quiet" onClick={() => cancel(order.id)}>Cancel order</button>
              )}
            </OrderRoute>
          </li>
        ))}
      </ul>
    </div>
  );
}
