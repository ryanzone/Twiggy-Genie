// The list of tool calls the assistant made.
export default function ToolTrace({ calls }) {
  if (!calls.length) return <p className="muted">Each search and cart change shows up here</p>;
  return (
    <ol className="trace">
      {calls.map((call) => (
        <li key={call.key}>
          <details>
            <summary>{call.name}</summary>
            <pre>{JSON.stringify(call.arguments)}</pre>
            {call.result !== undefined && (
              <pre className={call.ok ? "" : "error"}>{call.result}</pre>
            )}
          </details>
        </li>
      ))}
    </ol>
  );
}
