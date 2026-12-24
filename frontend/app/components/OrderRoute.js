// Where the newest order is, as stops on a route.
const STOPS = [
  ["PLACED", "Placed"], ["ACCEPTED", "Accepted"], ["PREPARING", "Preparing"],
  ["OUT_FOR_DELIVERY", "Out for delivery"], ["DELIVERED", "Delivered"],
];

export default function OrderRoute({ order }) {
  if (order.status === "CANCELLED") return <p className="muted">Order #{order.id} was cancelled</p>;
  const at = STOPS.findIndex(([status]) => status === order.status);
  const last = STOPS.length - 1;
  return (
    <ol className="route">
      {STOPS.map(([status, label], index) => (
        <li key={status}
            data-state={index < at || (index === at && at === last) ? "done" : index === at ? "now" : "next"}
            aria-current={index === at ? "step" : undefined}>
          {label}
        </li>
      ))}
    </ol>
  );
}
