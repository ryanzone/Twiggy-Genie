// The list of tool calls the assistant made.
const NAMES = {
  search_restaurants: "Searched restaurants", get_menu: "Read a menu", add_to_cart: "Changed your cart",
  view_cart: "Checked your cart", preview_order: "Wrote your bill", place_order: "Placed your order",
  track_order: "Tracked your order", cancel_order: "Cancelled your order",
};

// Open a line to see the real tool call and what came back.
export default function ToolTrace({ calls }) {
  return (
    <ol className="trace">
      {calls.map((call) => (
        <li key={call.key}>
          <details>
            <summary>{NAMES[call.name] ?? call.name}</summary>
            <pre>{call.name} {JSON.stringify(call.arguments)}</pre>
            {call.result !== undefined && (
              <pre className={call.ok ? "" : "error"}>{call.result}</pre>
            )}
          </details>
        </li>
      ))}
    </ol>
  );
}
