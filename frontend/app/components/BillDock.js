// The bill waits in the corner. Nothing is ordered until the user opens it and says yes.
export default function BillDock({ total, onOpen, disabled }) {
  return (
    <button type="button" className="dock" onClick={onOpen} disabled={disabled}>
      <span>Your bill</span>
      <strong>₹{total}</strong>
      <small>Review and order</small>
    </button>
  );
}
