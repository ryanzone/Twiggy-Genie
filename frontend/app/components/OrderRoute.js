// A card that follows one order: a rider moves along the road as the status changes.
const STOPS = [
  ["PLACED", "Placed", "Order sent to the restaurant"],
  ["ACCEPTED", "Accepted", "The restaurant said yes"],
  ["PREPARING", "Cooking", "The kitchen is cooking"],
  ["OUT_FOR_DELIVERY", "On the way", "Your food is on the road"],
  ["DELIVERED", "Delivered", "Enjoy your food"],
];

export default function OrderRoute({ order, children }) {
  if (order.status === "CANCELLED") {
    return (
      <article className="delivery cancelled">
        <strong>Order #{order.id} was cancelled</strong>
        {children}
      </article>
    );
  }
  const at = Math.max(0, STOPS.findIndex(([status]) => status === order.status));
  const done = at === STOPS.length - 1;
  const share = at / (STOPS.length - 1);
  return (
    <article className={done ? "delivery done" : "delivery"}>
      <div className="delivery-top">
        <span>Order #{order.id}{order.total ? ` · ₹${order.total}` : ""}</span>
        {!done && <span className="live">Live</span>}
      </div>
      {/* The key restarts the entrance animation every time the words change. */}
      <p key={order.status} className="headline">{STOPS[at][2]}</p>
      {!done && order.eta_minutes && <p className="eta">About {order.eta_minutes} min from ordering</p>}
      <div className="road" style={{ "--share": share }} aria-hidden="true">
        <span className="travelled" />
        {/* One dot for each stop: green once reached, pulsing where the order is now. */}
        {STOPS.map(([status], index) => (
          <span key={status} className="stop" style={{ left: `${(index / (STOPS.length - 1)) * 100}%` }}
                data-state={index < at || done ? "done" : index === at ? "now" : "next"} />
        ))}
        <span className="rider">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8"
               strokeLinecap="round" strokeLinejoin="round">
            <circle cx="6" cy="17" r="2.5" /><circle cx="18" cy="17" r="2.5" />
            <path d="M8.5 17h7l2-8h-3M17.5 9l2 6M4 13h7v-3H4z" />
          </svg>
        </span>
      </div>
      <ol className="stops">
        {STOPS.map(([status, label], index) => (
          <li key={status} data-state={index < at || done ? "done" : index === at ? "now" : "next"}
              aria-current={index === at ? "step" : undefined}>{label}</li>
        ))}
      </ol>
      {children}
    </article>
  );
}
