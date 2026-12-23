import { useRef, useState } from "react";
import { Modal } from "../Modal";
import { cornersAreValid, wholePhoto } from "./scan";
import type { Corners, Point } from "./scan";

type Props = {
  photoUrl: string;
  corners: Corners;
  clean: boolean;
  onSave: (corners: Corners, clean: boolean) => void;
  onClose: () => void;
};

const names = ["Top left", "Top right", "Bottom right", "Bottom left"];
const steps: Record<string, Point> = {
  ArrowLeft: { x: -0.01, y: 0 },
  ArrowRight: { x: 0.01, y: 0 },
  ArrowUp: { x: 0, y: -0.01 },
  ArrowDown: { x: 0, y: 0.01 },
};
const keepInside = (n: number) => Math.min(1, Math.max(0, n));

// Drag the four dots onto the corners of the paper.
export default function CropEditor({ photoUrl, corners: first, clean: firstClean, onSave, onClose }: Props) {
  const [corners, setCorners] = useState(first);
  const [clean, setClean] = useState(firstClean);
  const box = useRef<HTMLDivElement>(null);
  const valid = cornersAreValid(corners);

  function move(index: number, x: number, y: number) {
    const point = { x: keepInside(x), y: keepInside(y) };
    setCorners((old) => old.map((p, i) => (i === index ? point : p)) as Corners);
  }

  return (
    <Modal title="Fit the page" onClose={onClose}>
      <p className="muted">Drag the four dots to the corners of your paper.</p>
      <div className="crop" ref={box}>
        <img src={photoUrl} alt="Your photo" draggable={false} />
        <svg viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">
          <polygon points={corners.map((p) => `${p.x},${p.y}`).join(" ")} className={valid ? "" : "bad"} />
        </svg>
        {corners.map((p, i) => (
          <button
            key={names[i]}
            type="button"
            className="corner"
            aria-label={`${names[i]} corner. Use the arrow keys to move it.`}
            style={{ left: `${p.x * 100}%`, top: `${p.y * 100}%` }}
            onPointerDown={(e) => e.currentTarget.setPointerCapture(e.pointerId)}
            onPointerMove={(e) => {
              const area = box.current?.getBoundingClientRect();
              if (!area || !e.currentTarget.hasPointerCapture(e.pointerId)) return;
              move(i, (e.clientX - area.left) / area.width, (e.clientY - area.top) / area.height);
            }}
            onKeyDown={(e) => {
              const step = steps[e.key];
              if (!step) return;
              e.preventDefault();
              move(i, p.x + step.x, p.y + step.y);
            }}
          />
        ))}
      </div>
      {!valid && <p className="error" role="alert">The dots are crossed. Put each one on its own corner.</p>}
      <label className="tick">
        <input type="checkbox" checked={clean} onChange={(e) => setClean(e.target.checked)} />
        Make the paper white and the writing clear
      </label>
      <div className="actions">
        <button type="button" className="secondary" onClick={() => setCorners(wholePhoto)}>Whole photo</button>
        <button type="button" className="primary" disabled={!valid} onClick={() => onSave(corners, clean)}>Done</button>
      </div>
    </Modal>
  );
}
