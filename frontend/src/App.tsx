import { useEffect, useState } from "react";
import { getMe, logout } from "./api";
import type { User } from "./api";
import Dashboard from "./Dashboard";
import Icon from "./Icon";
import Layout from "./Layout";
import Login from "./Login";
import { menus } from "./menus";

// The page name is kept in the address, for example localhost:5173/#fees
const pageFromAddress = () => window.location.hash.slice(1);

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [pageId, setPageId] = useState(pageFromAddress);

  useEffect(() => {
    getMe()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));

    const onHashChange = () => {
      setPageId(pageFromAddress());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  if (loading) return <p className="loading">Loading...</p>;
  if (!user) return <Login onLogin={setUser} />;

  // Someone who types a page their role doesn't have gets the dashboard.
  const pages = menus[user.role];
  const page = pages.find((p) => p.id === pageId) ?? pages[0];

  function handleLogout() {
    logout();
    window.location.hash = "";
    setUser(null);
  }

  return (
    <Layout user={user} page={page.id} onLogout={handleLogout}>
      {page.id === "dashboard" ? (
        <Dashboard user={user} />
      ) : (
        <section className="card empty">
          <span className="tile blue"><Icon name={page.icon} size={32} /></span>
          <h2>{page.label}</h2>
          <p className="muted">This page is built in Stage {page.stage}.</p>
          <a href="#dashboard">Back to dashboard</a>
        </section>
      )}
    </Layout>
  );
}
