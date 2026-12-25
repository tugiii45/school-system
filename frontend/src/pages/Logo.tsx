import { useEffect, useState } from "react";
import { api, apiFetch } from "../api";
import { loadBrand } from "../brand";

// The school's logo. The app and every document use it.
export default function Logo({ hasLogo, onChange }: { hasLogo: boolean; onChange: () => Promise<void> }) {
  const [picture, setPicture] = useState("");
  const [version, setVersion] = useState(0); // goes up after each new logo, to load it again
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!hasLogo) return;
    let address = "";
    let closed = false;
    void (async () => {
      try {
        const res = await apiFetch("/school/logo/");
        if (!res.ok || closed) return;
        address = URL.createObjectURL(await res.blob());
        if (closed) URL.revokeObjectURL(address);
        else setPicture(address);
      } catch {
        // No picture is shown. The rest of the page still works.
      }
    })();
    return () => {
      closed = true;
      URL.revokeObjectURL(address);
    };
  }, [hasLogo, version]);

  async function change(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await action();
      await onChange();
      void loadBrand();
      setVersion((v) => v + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the logo.");
    } finally {
      setBusy(false);
    }
  }

  function upload(file: File | undefined) {
    if (!file) return;
    const form = new FormData();
    form.set("logo", file);
    void change(() => api("/school/logo/", "POST", form));
  }

  return (
    <div className="logo-row">
      {hasLogo && picture ? <img src={picture} alt="School logo" /> : <span className="logo-empty">No logo</span>}
      <div>
        <strong>Logo</strong>
        <p className="muted">For the menu, the login page and every printed document. Use a square PNG or JPG. Without one, documents show the school's initials.</p>
        <div className="buttons">
          <label className={`secondary file-button ${busy ? "off" : ""}`}>
            {busy ? "Saving..." : hasLogo ? "Change logo" : "Upload logo"}
            <input type="file" accept="image/png,image/jpeg,image/webp" disabled={busy} onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
          </label>
          {hasLogo && <button className="link danger" disabled={busy} onClick={() => window.confirm("Remove the school logo?") && void change(() => api("/school/logo/", "DELETE"))}>Remove</button>}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
      </div>
    </div>
  );
}
