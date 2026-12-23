import { useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { HelperSettings } from "../types";
import { useApi } from "../useApi";
import Worries from "./Worries";

const services = {
  practice: "Practice mode (ready-made replies)",
  ollama: "Ollama (on the school's own computer)",
  claude: "Claude (paid, over the internet)",
};

export default function HelperAdmin() {
  const settings = useApi<HelperSettings>("/helper/settings/");
  const [editing, setEditing] = useState(false);

  async function save(values: Record<string, string>) {
    await api("/helper/settings/", "PATCH", { is_on: values.is_on === "yes", daily_limit: Number(values.daily_limit) });
    await settings.reload();
  }

  return (
    <>
      <Worries />
      <section className="card">
        <div className="card-head">
          <h2>AI helper settings</h2>
          <button className="primary" disabled={!settings.data} onClick={() => setEditing(true)}>Edit</button>
        </div>
        {settings.error && <p className="error" role="alert">{settings.error}</p>}
        {settings.data && (
          <dl>
            <dt>For the whole school</dt><dd>{settings.data.is_on ? "On" : "Off"}</dd>
            <dt>Questions for each child</dt><dd>{settings.data.daily_limit} a day</dd>
            <dt>AI service</dt><dd>{services[settings.data.service] ?? settings.data.service}</dd>
          </dl>
        )}
      </section>
      {editing && settings.data && (
        <FormModal title="AI helper settings" onClose={() => setEditing(false)} onSave={save}>
          <label>For the whole school
            <select name="is_on" defaultValue={settings.data.is_on ? "yes" : "no"}>
              <option value="yes">On</option>
              <option value="no">Off</option>
            </select>
          </label>
          <label>Questions a day for each child
            <input name="daily_limit" type="number" min={1} max={100} defaultValue={settings.data.daily_limit} required />
          </label>
        </FormModal>
      )}
    </>
  );
}
