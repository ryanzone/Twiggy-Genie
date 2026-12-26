// The page links, with a highlight that slides to the page you are on.
import { useEffect, useRef, useState } from "react";

export default function Nav({ pages, page, onPick }) {
  const nav = useRef(null);
  const [spot, setSpot] = useState(null);

  // Measure the current link again whenever the bar changes size.
  useEffect(() => {
    const measure = () => {
      const current = nav.current.querySelector('[aria-current="page"]');
      setSpot({ width: current.offsetWidth, height: current.offsetHeight,
                transform: `translate(${current.offsetLeft}px, ${current.offsetTop}px)` });
    };
    const sizes = new ResizeObserver(measure);
    sizes.observe(nav.current);
    measure();
    return () => sizes.disconnect();
  }, [page]);

  return (
    <nav ref={nav} aria-label="Pages">
      {spot && <span className="glider" style={spot} aria-hidden="true" />}
      {pages.map(([key, label]) => (
        <button key={key} type="button" aria-current={page === key ? "page" : undefined}
                data-sound="page" onClick={() => onPick(key)}>{label}</button>
      ))}
    </nav>
  );
}
