// The cart, drawn like a printed bill.
export default function Cart({ cart }) {
  if (!cart?.items.length) return <p className="muted">Nothing yet</p>;
  return (
    <div className="bill">
      <p className="shop">{cart.restaurant_name}</p>
      <ul>
        {cart.items.map((item) => (
          <li key={item.dish_id}>
            <span>{item.quantity} × {item.name}</span>
            <span>₹{item.line_total}</span>
          </li>
        ))}
      </ul>
      <p className="total"><span>Total</span><span>₹{cart.total}</span></p>
      {cart.eta_minutes && <p className="muted">About {cart.eta_minutes} min</p>}
      {cart.warnings.map((warning) => <p key={warning} className="error">{warning}</p>)}
    </div>
  );
}
