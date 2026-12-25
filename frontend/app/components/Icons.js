// The small line drawings used on buttons.
function Icon({ path }) {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.5"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={path} />
    </svg>
  );
}

export const Mic = () => <Icon path="M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v3M9 21h6" />;
export const Stop = () => <Icon path="M7 7h10v10H7z" />;
// A speech bubble with a voice wave: read the reply aloud (not the sound-effects speaker).
export const ReadAloud = () => <Icon path="M4 4h16v12H10l-6 4zM8 9v2M12 7v6M16 9v2" />;
export const Shuffle = () => <Icon path="M3 7h4l10 10h4M3 17h4l3-3M14 10l3-3h4M18 4l3 3-3 3M18 14l3 3-3 3" />;
export const Sliders = () => <Icon path="M4 7h10M18 7h2M14 5v4M4 17h2M10 17h10M6 15v4" />;
