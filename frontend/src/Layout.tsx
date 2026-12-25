import { useState } from "react";
import type { ReactNode } from "react";
import type { User } from "./api";
import Icon from "./Icon";
import { pagesFor, roleNames } from "./menus";
import OfflineBar from "./OfflineBar";
import SchoolLogo from "./SchoolLogo";

type Props = { user: User; page: string; onLogout: () => void; onPassword: () => void; onTwoStep: () => void; children: ReactNode };

// The frame around every page: blue sidebar, top bar and footer.
export default function Layout({ user, page, onLogout, onPassword, onTwoStep, children }: Props) {
  const [menuOpen, setMenuOpen] = useState(() => window.innerWidth > 900);
  const [search, setSearch] = useState("");
  const pages = pagesFor(user);
  const title = pages.find((p) => p.id === page)?.label ?? "Dashboard";
  const name = `${user.first_name} ${user.last_name}`.trim() || user.username;
  const query = search.trim().toLowerCase();
  const found = query ? pages.filter((p) => p.label.toLowerCase().includes(query)) : [];

  function closeOnPhone() {
    if (window.innerWidth <= 900) setMenuOpen(false);
  }

  return (
    <div className={menuOpen ? "app" : "app menu-closed"}>
      <aside className="sidebar" inert={!menuOpen}>
        <div className="brand">
          <SchoolLogo size={64} tile />
          <strong>{user.school_name}</strong>
          <span>{roleNames[user.role]} Portal</span>
        </div>
        <nav aria-label="Main menu">
          {pages.map((p) => (
            <a
              key={p.id}
              href={`#${p.id}`}
              aria-current={p.id === page ? "page" : undefined}
              onClick={closeOnPhone}
            >
              <Icon name={p.icon} /> {p.label}
            </a>
          ))}
          <button className="menu-button" onClick={() => { closeOnPhone(); onPassword(); }}>
            <Icon name="lock" /> Change password
          </button>
          <button className="menu-button" onClick={() => { closeOnPhone(); onTwoStep(); }}>
            <Icon name="shield" /> 2-step verification
          </button>
          <button className="logout" onClick={onLogout}>
            <Icon name="logout" /> Log out
          </button>
        </nav>
      </aside>
      <button className="backdrop" aria-label="Close menu" onClick={() => setMenuOpen(false)} />

      <div className="content">
        <header className="topbar">
          <button className="icon-button" aria-label="Toggle menu" aria-expanded={menuOpen} onClick={() => setMenuOpen(!menuOpen)}>
            <Icon name="menu" size={24} />
          </button>
          <h1>{title}</h1>
          <div className="search">
            <Icon name="search" size={18} />
            <input
              type="search"
              aria-label="Search pages"
              placeholder="Search pages..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {query && (
              <div className="search-results">
                {found.map((p) => (
                  <a key={p.id} href={`#${p.id}`} onClick={() => setSearch("")}>
                    <Icon name={p.icon} size={18} /> {p.label}
                  </a>
                ))}
                {found.length === 0 && <p className="muted">No page found</p>}
              </div>
            )}
          </div>
          <a className="icon-button" href="#notices" aria-label="Notice board">
            <Icon name="bell" size={22} />
          </a>
          <div className="who">
            <span className="avatar">{name.charAt(0).toUpperCase()}</span>
            <span className="who-text">
              <strong>{name}</strong>
              <small>{roleNames[user.role]}</small>
            </span>
          </div>
        </header>
        <OfflineBar user={user} />
        <main>{children}</main>
        <footer>© {new Date().getFullYear()} {user.school_name}</footer>
      </div>
    </div>
  );
}
