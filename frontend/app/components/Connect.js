// The MCP link, so another AI app can use Twiggy.
import { useEffect, useState } from "react";
import { getToken } from "../api";

export default function Connect() {
  const [url, setUrl] = useState("");
  const [copied, setCopied] = useState("");
  useEffect(() => setUrl(`${location.origin}/mcp`), []);

  const command = `claude mcp add --transport http twiggy ${url} --header "Authorization: Bearer <your token>"`;

  async function copy(label, text) {
    await navigator.clipboard.writeText(text);
    setCopied(`${label} copied`);
  }

  return (
    <div className="sheet narrow">
      <h1>MCP link</h1>
      <p className="muted">Streamable HTTP. It needs your token, which acts as you: share it only with apps you trust.</p>
      <code className="code">{url}</code>
      <code className="code">{command}</code>
      <div className="buy">
        <button type="button" className="quiet" onClick={() => copy("Link", url)}>Copy link</button>
        <button type="button" className="quiet" onClick={() => copy("Command", command)}>Copy command</button>
        <button type="button" className="quiet" onClick={() => copy("Token", getToken())}>Copy token</button>
      </div>
      <p className="muted" role="status">{copied}</p>
      {url.includes("localhost") && (
        <p className="muted">This link works on this computer only. After you deploy, open this page there for the public link.</p>
      )}
    </div>
  );
}
