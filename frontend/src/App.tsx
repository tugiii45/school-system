import { useEffect, useState } from "react";
import { getMe, inStudentView, logout, OfflineError, savedUser } from "./api";
import type { User } from "./api";
import Dashboard from "./Dashboard";
import Icon from "./Icon";
import Layout from "./Layout";
import Login from "./Login";
import { pagesFor } from "./menus";
import { forget, waitingCount } from "./offline";
import Assignments from "./pages/Assignments";
import Accounts from "./pages/Accounts";
import Attendance from "./pages/Attendance";
import ChildAssignments from "./pages/ChildAssignments";
import ChildAttendance from "./pages/ChildAttendance";
import ChildFees from "./pages/ChildFees";
import ChildResults from "./pages/ChildResults";
import Children from "./pages/Children";
import Classes from "./pages/Classes";
import FeeStructures from "./pages/FeeStructures";
import Learners from "./pages/Learners";
import MyClass from "./pages/MyClass";
import Notices from "./pages/Notices";
import Payments from "./pages/Payments";
import People from "./pages/People";
import Results from "./pages/Results";
import Settings from "./pages/Settings";
import StudentApp from "./student/StudentApp";

// The page name is kept in the address, for example localhost:5173/#fees
const pageFromAddress = () => window.location.hash.slice(1);

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [student, setStudent] = useState(inStudentView);
  const [loading, setLoading] = useState(!student);
  const [pageId, setPageId] = useState(pageFromAddress);

  useEffect(() => {
    if (student) return;
    getMe()
      .then(setUser)
      .catch((err) => setUser(err instanceof OfflineError ? savedUser() : null))
      .finally(() => setLoading(false));

    // Back online: check that the login is still good.
    const onOnline = () => void getMe().then((me) => setUser((now) => (now ? me : now))).catch(() => undefined);
    window.addEventListener("online", onOnline);
    return () => window.removeEventListener("online", onOnline);
  }, [student]);

  useEffect(() => {
    const onHashChange = () => {
      setPageId(pageFromAddress());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  if (student) {
    return <StudentApp onExit={() => { logout(); setUser(null); setStudent(false); }} />;
  }
  if (loading) return <p className="loading">Loading...</p>;
  if (!user) return <Login onLogin={setUser} />;

  // Someone who types a page their role doesn't have gets the dashboard.
  const pages = pagesFor(user);
  const page = pages.find((p) => p.id === pageId) ?? pages[0];

  function handleLogout() {
    if (!user) return;
    const waiting = waitingCount(user.id);
    if (waiting && !window.confirm("You have attendance that is not sent yet. If you log out now, it is lost. Log out anyway?")) return;
    forget(user.id);
    logout();
    window.location.hash = "";
    setUser(null);
  }

  function showPage(currentUser: User) {
    switch (page.id) {
      case "dashboard": return <Dashboard user={currentUser} />;
      case "learners": return <Learners />;
      case "classes": return <Classes />;
      case "people": return <People me={currentUser} />;
      case "my-class": return <MyClass />;
      case "children": return <Children />;
      case "fee-structures": return <FeeStructures />;
      case "accounts": return <Accounts canWrite />;
      case "arrears": return <Accounts canWrite owingOnly />;
      case "payments": return <Payments />;
      case "fees":
        return currentUser.role === "parent" ? <ChildFees /> : <Accounts canWrite={false} />;
      case "results":
        return currentUser.role === "parent" ? <ChildResults /> : <Results user={currentUser} />;
      case "assignments":
        return currentUser.role === "parent"
          ? <ChildAssignments onStudentView={() => { window.location.hash = ""; setStudent(true); }} />
          : <Assignments />;
      case "attendance":
        return currentUser.role === "parent" ? <ChildAttendance /> : <Attendance user={currentUser} />;
      case "notices": return <Notices canWrite={currentUser.role === "admin"} />;
      case "settings":
        return <Settings onRename={(name) => setUser({ ...currentUser, school_name: name })} />;
      default:
        return (
          <section className="card empty">
            <span className="tile blue"><Icon name={page.icon} size={32} /></span>
            <h2>{page.label}</h2>
            <p className="muted">This page is built in Stage {page.stage}.</p>
            <a href="#dashboard">Back to dashboard</a>
          </section>
        );
    }
  }

  return (
    <Layout user={user} page={page.id} onLogout={handleLogout}>
      {showPage(user)}
    </Layout>
  );
}
