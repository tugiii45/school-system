import { useState } from "react";
import { api } from "../api";
import type { User } from "../api";
import { roleNames } from "../menus";
import { FormModal } from "../Modal";
import type { Account } from "../types";
import { useApi } from "../useApi";

const roles = Object.entries(roleNames);

export default function People({ me }: { me: User }) {
  const users = useApi<Account[]>("/users/");
  const [role, setRole] = useState("");
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [editing, setEditing] = useState<Account | "new" | null>(null);

  const current = editing === "new" ? null : editing;
  const words = search.trim().toLowerCase();
  const shown = (users.data ?? []).filter(
    (u) =>
      (!role || u.role === role) &&
      `${u.first_name} ${u.last_name} ${u.username} ${u.phone}`.toLowerCase().includes(words),
  );

  async function twoStepOff(user: Account) {
    if (!window.confirm(`Turn off 2-step verification for ${user.first_name} ${user.last_name}? First make sure it is really them, for example by calling the phone number we have.`)) return;
    setError("");
    try {
      await api(`/users/${user.id}/two-step-off/`, "POST");
      await users.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not turn it off.");
    }
  }

  async function save({ password, is_active, ...rest }: Record<string, string>) {
    const body = {
      ...rest,
      ...(password && { password }),
      ...(is_active && { is_active: is_active === "yes" }),
    };
    if (current) await api(`/users/${current.id}/`, "PATCH", body);
    else await api("/users/", "POST", body);
    await users.reload();
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Staff &amp; Parents</h2>
        <button className="primary" onClick={() => setEditing("new")}>Add account</button>
      </div>
      <div className="filters">
        <input type="search" aria-label="Search accounts" placeholder="Name, username or phone" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Role" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="">All roles</option>
          {roles.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
        </select>
      </div>
      {(error || users.error) && <p className="error" role="alert">{error || users.error}</p>}
      <div className="table-wrap">
        <table>
          <thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Phone</th><th>Account</th><th><span className="hidden">Actions</span></th></tr></thead>
          <tbody>
            {shown.map((u) => (
              <tr key={u.id}>
                <td>{`${u.first_name} ${u.last_name}`.trim() || <span className="muted">No name</span>}</td>
                <td>{u.username}</td>
                <td>{roleNames[u.role]}</td>
                <td>{u.phone || <span className="muted">None</span>}</td>
                <td><span className={`badge ${u.is_active ? "green" : "red"}`}>{u.is_active ? "On" : "Off"}</span>{" "}
                  {u.two_step && <span className="badge blue">2-step</span>}</td>
                <td className="row-actions">
                  {u.two_step && u.id !== me.id && (
                    <button className="link" onClick={() => void twoStepOff(u)} aria-label={`Turn off 2-step verification for ${u.username}`}>Turn off 2-step</button>
                  )}
                  <button className="link" onClick={() => setEditing(u)} aria-label={`Edit ${u.username}`}>Edit</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {users.data && shown.length === 0 && <p className="muted none">No accounts to show.</p>}

      {editing && (
        <FormModal title={current ? "Edit account" : "Add account"} onClose={() => setEditing(null)} onSave={save}>
          <label>First name<input name="first_name" defaultValue={current?.first_name} maxLength={150} required /></label>
          <label>Last name<input name="last_name" defaultValue={current?.last_name} maxLength={150} required /></label>
          <label>Username<input name="username" defaultValue={current?.username} maxLength={150} autoComplete="off" required /></label>
          <label>Phone<input name="phone" type="tel" defaultValue={current?.phone} maxLength={15} /></label>
          <label>Email (optional)<input name="email" type="email" defaultValue={current?.email} /></label>
          {current?.id !== me.id && (
            <label>Role
              <select name="role" defaultValue={current?.role ?? ""} required>
                <option value="" disabled>Choose</option>
                {roles.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
          )}
          {current?.id !== me.id && (
            <label>{current ? "New password (leave empty to keep)" : "First password"}
              <input name="password" type="text" autoComplete="off" spellCheck={false} minLength={8} required={!current} />
              <small className="muted">They choose their own when they log in with it.</small>
            </label>
          )}
          {current && current.id !== me.id && (
            <label>Can log in
              <select name="is_active" defaultValue={current.is_active ? "yes" : "no"}>
                <option value="yes">Yes</option>
                <option value="no">No, switch off</option>
              </select>
            </label>
          )}
        </FormModal>
      )}
    </section>
  );
}
