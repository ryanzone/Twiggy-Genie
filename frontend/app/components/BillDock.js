// The bill waits in the corner. Nothing is ordered until the user opens it and says yes.
export default function BillDock({ total, over, onOpen, disabled }) {
  return (
    <button type="button" className={over ? "dock over" : "dock"} data-sound="none" onClick={onOpen}
            disabled={disabled}>
      <span>Your bill</span>
      <strong>₹{total}</strong>
      <small>{over ? "Over your budget" : "Review and order"}</small>
    </button>
  );
}
