import { useState } from "react";
import type { Account } from "../types";
import { useApi } from "../useApi";

// The parent part of the Add learner form.
export default function ParentFields() {
  const [mode, setMode] = useState("new");
  const users = useApi<Account[]>("/users/");
  const parents = (users.data ?? []).filter((u) => u.role === "parent" && u.is_active);

  return (
    <>
      <h3 className="wide form-part">Parent</h3>
      <label className="wide">Which parent?
        <select name="parent_mode" value={mode} onChange={(e) => setMode(e.target.value)}>
          <option value="new">New parent</option>
          <option value="known">Parent already here (a brother or sister is in the school)</option>
          <option value="none">Add the parent later</option>
        </select>
      </label>
      {mode === "new" && (
        <>
          <label>Parent's first name<input name="parent_first_name" maxLength={150} autoComplete="off" required /></label>
          <label>Parent's last name<input name="parent_last_name" maxLength={150} autoComplete="off" required /></label>
          <label>Parent's phone<input name="parent_phone" type="tel" maxLength={20} placeholder="0712 345 678" autoComplete="off" required /></label>
          <label>Parent's email (optional)<input name="parent_email" type="email" autoComplete="off" /></label>
        </>
      )}
      {mode === "known" && (
        <label>Parent
          <select name="parent_id" defaultValue="" required>
            <option value="" disabled>{users.data ? "Choose a parent" : "Loading..."}</option>
            {parents.map((u) => <option key={u.id} value={u.id}>{u.first_name} {u.last_name} ({u.phone || u.username})</option>)}
          </select>
        </label>
      )}
      {mode !== "none" && (
        <label>Relationship
          <select name="relationship" defaultValue="mother">
            <option value="mother">Mother</option>
            <option value="father">Father</option>
            <option value="guardian">Guardian</option>
          </select>
        </label>
      )}
      {mode === "new" && <p className="muted wide">The phone number becomes the parent's username. You get a first password to give them.</p>}
      {users.error && <p className="error wide" role="alert">{users.error}</p>}
    </>
  );
}
