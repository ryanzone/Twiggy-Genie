// Grey bars that stand in for content while it loads.
export default function Skeleton({ rows = 3, label = "Loading" }) {
  return (
    <div className="skeleton" role="status" aria-label={label}>
      {Array.from({ length: rows }, (_, i) => <span key={i} style={{ width: `${90 - (i % 3) * 18}%` }} />)}
    </div>
  );
}
