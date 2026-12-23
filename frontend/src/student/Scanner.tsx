import { useEffect, useRef, useState } from "react";
import CropEditor from "./CropEditor";
import { loadPhoto, scanPage, wholePhoto } from "./scan";
import type { Corners, ScannedPage } from "./scan";

export type Page = ScannedPage & {
  id: number;
  photo: Blob;
  photoUrl: string;
  url: string;
  corners: Corners;
  clean: boolean;
};

const MAX_PAGES = 10;
let nextId = 1;

type Props = { pages: Page[]; onChange: (pages: Page[]) => void; onBusy: (busy: boolean) => void };

export default function Scanner({ pages, onChange, onBusy }: Props) {
  const [editing, setEditing] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const current = pages.find((p) => p.id === editing);

  // Free the pictures' memory when the child leaves this page.
  const latest = useRef(pages);
  useEffect(() => {
    latest.current = pages;
  }, [pages]);
  useEffect(() => () => latest.current.forEach(forget), []);

  async function work(action: () => Promise<void>) {
    setBusy(true);
    onBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The photo could not be used.");
    } finally {
      setBusy(false);
      onBusy(false);
    }
  }

  function addPhotos(files: File[]) {
    return work(async () => {
      const room = MAX_PAGES - pages.length;
      const added: Page[] = [];
      try {
        for (const file of files.slice(0, room)) {
          const photo = await loadPhoto(file);
          const scan = await scanPage(photo, wholePhoto, true);
          added.push({
            ...scan,
            id: nextId++,
            photo,
            photoUrl: URL.createObjectURL(photo),
            url: URL.createObjectURL(scan.blob),
            corners: wholePhoto,
            clean: true,
          });
        }
      } finally {
        onChange([...pages, ...added]); // keep the good ones even if one failed
      }
      if (files.length > room) setError(`You can add up to ${MAX_PAGES} pages.`);
      if (added.length === 1) setEditing(added[0].id);
    });
  }

  function saveCrop(page: Page, corners: Corners, clean: boolean) {
    setEditing(null);
    return work(async () => {
      const scan = await scanPage(page.photo, corners, clean);
      URL.revokeObjectURL(page.url);
      const fresh = { ...page, ...scan, corners, clean, url: URL.createObjectURL(scan.blob) };
      onChange(pages.map((p) => (p.id === page.id ? fresh : p)));
    });
  }

  function moveUp(index: number) {
    const next = [...pages];
    [next[index - 1], next[index]] = [next[index], next[index - 1]];
    onChange(next);
  }

  // Two buttons: on a phone the first opens the camera and the second the gallery.
  const picker = (label: string, camera: boolean) => (
    <label className={`file-button ${camera ? "primary" : "secondary"}`}>
      {label}
      <input
        type="file"
        accept="image/*"
        multiple={!camera}
        capture={camera ? "environment" : undefined}
        disabled={busy || pages.length >= MAX_PAGES}
        onChange={(e) => {
          const files = [...(e.target.files ?? [])];
          e.target.value = ""; // so the same photo can be chosen again
          if (files.length) void addPhotos(files);
        }}
      />
    </label>
  );

  return (
    <div>
      <div className="file-buttons">
        {picker(pages.length ? "Scan next page" : "Scan a page", true)}
        {picker("Choose photos", false)}
      </div>
      {busy && <p className="muted" role="status">Working on your page...</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {pages.some((p) => p.corners === wholePhoto) && (
        <p className="muted fit-tip">Can you see the table around a page? Press Fit to cut it away.</p>
      )}
      {pages.length > 0 && (
        <ol className="scans">
          {pages.map((p, i) => (
            <li key={p.id}>
              <img src={p.url} alt={`Page ${i + 1}`} />
              <strong>Page {i + 1}</strong>
              <div>
                <button type="button" className="link" disabled={busy} onClick={() => setEditing(p.id)}>Fit</button>
                {i > 0 && <button type="button" className="link" disabled={busy} onClick={() => moveUp(i)} aria-label={`Move page ${i + 1} earlier`}>Earlier</button>}
                <button
                  type="button"
                  className="link danger"
                  disabled={busy}
                  aria-label={`Remove page ${i + 1}`}
                  onClick={() => {
                    forget(p);
                    onChange(pages.filter((other) => other.id !== p.id));
                  }}
                >
                  Remove
                </button>
              </div>
            </li>
          ))}
        </ol>
      )}
      {current && (
        <CropEditor
          photoUrl={current.photoUrl}
          corners={current.corners}
          clean={current.clean}
          onClose={() => setEditing(null)}
          onSave={(corners, clean) => void saveCrop(current, corners, clean)}
        />
      )}
    </div>
  );
}

function forget(page: Page) {
  URL.revokeObjectURL(page.photoUrl);
  URL.revokeObjectURL(page.url);
}
