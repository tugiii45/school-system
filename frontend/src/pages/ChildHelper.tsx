import { useState } from "react";
import { api } from "../api";
import type { ChildHelperData } from "../types";
import { useApi } from "../useApi";
import { ChatList } from "./HelperChats";

// The parent decides whether a child may use the AI helper, and reads the chats.
export default function ChildHelper() {
  const children = useApi<ChildHelperData[]>("/helper/children/");
  const [error, setError] = useState("");

  async function allow(child: ChildHelperData, yes: boolean) {
    setError("");
    try {
      await api(`/helper/children/${child.id}/permission/`, "POST", { allow: yes });
      await children.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }

  return (
    <>
      <section className="card">
        <h2 className="list-title">What is the AI helper?</h2>
        <p>
          A computer program (AI) that gives your child hints on homework. It is told not to give the answers,
          and it can make mistakes.
        </p>
        <ul className="plain">
          <li>The AI gets the homework, your child's class level and what your child types. The system adds no name, marks or fees.</li>
          <li>You and the teachers can read the homework questions.</li>
          <li>If a child writes something worrying, such as being unwell or unsafe, the school follows it up.</li>
        </ul>
      </section>

      {(error || children.error) && <p className="error" role="alert">{error || children.error}</p>}
      {children.data?.length === 0 && (
        <section className="card empty">
          <h2>No children linked yet</h2>
          <p className="muted">Ask the school office to link your child to your account.</p>
        </section>
      )}
      {children.data?.map((c) => (
        <section className="card" key={c.id}>
          <div className="card-head">
            <h2>{c.name} {c.is_active && <span className={`badge ${c.allowed ? "green" : "amber"}`}>{c.allowed ? "Allowed" : "Not allowed"}</span>}</h2>
            {c.is_active && c.has_consent && (
              <button className={c.allowed ? "secondary" : "primary"} onClick={() => void allow(c, !c.allowed)}>
                {c.allowed ? "Stop" : "Allow"}<span className="hidden"> the AI helper for {c.first_name}</span>
              </button>
            )}
          </div>
          {c.is_active && !c.has_consent && (
            <p className="warning">First give consent for {c.first_name} on the <a href="#children">My Children</a> page.</p>
          )}
          <ChatList chats={c.chats} />
        </section>
      ))}
    </>
  );
}
