// Your orders and where each one is.
import { useEffect, useState } from "react";
import { api } from "../api";
import OrderRoute from "./OrderRoute";
import Skeleton from "./Skeleton";
import { useData } from "./useData";

const ON_THE_WAY = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"];

export default function Orders() {
  const { data: orders, error, loading, reload } = useData("/api/orders");
  const [note, setNote] = useState("");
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

  return (
    <div className="sheet narrow">
      <h1>Orders</h1>
      {loading && <Skeleton rows={6} label="Loading your orders" />}
      {(error || note) && <p className="error">{error || note}</p>}
      {orders && !orders.length && <p className="muted">No orders yet</p>}
      <ul className="rows">
        {orders?.map((order) => (
          <li key={order.id} className="order">
            <div>
              <strong>Order #{order.id} · ₹{order.total}</strong>
              <span className="muted">{order.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")}</span>
              {ON_THE_WAY.includes(order.status) && (
                <span className="coming">Your order is coming, about {order.eta_minutes} min from ordering</span>
              )}
              {order.status === "DELIVERED" && <span className="muted">Delivered</span>}
              {["PLACED", "ACCEPTED"].includes(order.status) && (
                <button type="button" className="quiet" onClick={() => cancel(order.id)}>Cancel order</button>
              )}
            </div>
            <OrderRoute order={order} />
          </li>
        ))}
      </ul>
    </div>
  );
}
