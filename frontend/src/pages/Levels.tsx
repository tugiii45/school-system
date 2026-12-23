import { useState } from "react";
import { api } from "../api";
import { levelTones } from "../levels";
import { FormModal } from "../Modal";
import type { Level } from "../types";
import { useApi } from "../useApi";

// The 4 levels and their mark ranges, on the School Settings page.
export default function Levels() {
  const levels = useApi<Level[]>("/results/levels/");
  const [editing, setEditing] = useState(false);

  async function save(values: Record<string, string>) {
    const rows = levels.data?.map((l) => ({
      ...l,
      name: values[`name-${l.position}`],
      min_percent: l.position === 4 ? 0 : Number(values[`min-${l.position}`]),
    }));
    await api("/results/levels/", "PUT", rows);
    await levels.reload();
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Levels and mark ranges</h2>
        <button className="primary" disabled={!levels.data} onClick={() => setEditing(true)}>Edit</button>
      </div>
      {levels.error && <p className="error" role="alert">{levels.error}</p>}
      <table>
        <thead><tr><th>Level</th><th>Marks</th></tr></thead>
        <tbody>
          {levels.data?.map((l, i) => (
            <tr key={l.position}>
              <td className="wrap"><span className={`badge ${levelTones[l.position]}`}>{l.name}</span></td>
              <td>{l.min_percent}% to {i === 0 ? 100 : (levels.data?.[i - 1].min_percent ?? 0) - 1}%</td>
            </tr>
          ))}
        </tbody>
      </table>
      {editing && (
        <FormModal title="Levels and mark ranges" onClose={() => setEditing(false)} onSave={save}>
          <p className="wide muted">Each level runs from its own mark up to the next level. Changing a range also changes the levels on earlier report cards.</p>
          {levels.data?.flatMap((l) => [
            <label key={`n${l.position}`}>Level {l.position}
              <input name={`name-${l.position}`} defaultValue={l.name} maxLength={40} required />
            </label>,
            <label key={`m${l.position}`}>Starts at (%)
              <input name={`min-${l.position}`} type="number" min={0} max={100} defaultValue={l.min_percent} disabled={l.position === 4} required />
            </label>,
          ])}
        </FormModal>
      )}
    </section>
  );
}
