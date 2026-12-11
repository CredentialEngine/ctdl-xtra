// The top bar of a view one level down inside a side panel (a run, opened from the run bar or from the AI runs panel),
// as in a phone app: a large back arrow that goes up to the AI runs, the parent's name with what it holds now, the
// view's own title under it, and × to close. The bar spans the panel, so the arrow reads as the way out of the view.
import { Ico } from "../shell/icons";

interface NavBarProps {
  /** where the arrow goes: "AI runs" */ up: string;
  /** what the parent holds now: "2 working, 1 waiting" */ upNote?: string;
  title: string; titleId: string; onUp: () => void; onClose: () => void;
}

export function NavBar({ up, upNote, title, titleId, onUp, onClose }: NavBarProps) {
  const tip = `Back to ${up}: every AI run working now, waiting, and past, on every catalog`;
  return (
    <div className="nav-bar">
      <button className="nav-up" onClick={onUp} aria-label={`Back to ${up}`} title={tip}><Ico name="back" /></button>
      <div className="nav-titles">
        <button className="nav-parent" onClick={onUp} title={tip}>{up}{upNote && <span className="nav-count">: {upNote}</span>}</button>
        <h2 id={titleId} className="nav-title">{title}</h2>
      </div>
      <button className="ac-x" aria-label="Close" onClick={onClose}>×</button>
    </div>
  );
}
