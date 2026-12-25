import { useEffect, useState } from "react";
import { getMe, inStudentView, logout, OfflineError, savedUser } from "./api";
import type { User } from "./api";
import { loadBrand } from "./brand";
import { ChangePassword, FirstPassword } from "./ChangePassword";
import Dashboard from "./Dashboard";
import Layout from "./Layout";
import Login from "./Login";
import { pagesFor } from "./menus";
import { forget, waitingCount } from "./offline";
import TwoStep from "./TwoStep";
import Assignments from "./pages/Assignments";
import Accounts from "./pages/Accounts";
import Attendance from "./pages/Attendance";
import ChildAssignments from "./pages/ChildAssignments";
import ChildAttendance from "./pages/ChildAttendance";
import ChildFees from "./pages/ChildFees";
import ChildHelper from "./pages/ChildHelper";
import ChildResults from "./pages/ChildResults";
import Children from "./pages/Children";
import Classes from "./pages/Classes";
import FeeStructures from "./pages/FeeStructures";
import HelperAdmin from "./pages/HelperAdmin";
import HelperChats from "./pages/HelperChats";
import Learners from "./pages/Learners";
import MyClass from "./pages/MyClass";
import { ChildTimetable, TeacherTimetable } from "./pages/MyTimetable";
import Notices from "./pages/Notices";
import Payments from "./pages/Payments";
import People from "./pages/People";
import Results from "./pages/Results";
import Settings from "./pages/Settings";
import Sms from "./pages/Sms";
import Timetable from "./pages/Timetable";
import StudentApp from "./student/StudentApp";

// The page name is kept in the address, for example localhost:5173/#fees
const pageFromAddress = () => window.location.hash.slice(1);

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [student, setStudent] = useState(inStudentView);
  const [loading, setLoading] = useState(!student);
  const [pageId, setPageId] = useState(pageFromAddress);
  const [open, setOpen] = useState<"password" | "two-step" | null>(null);

  useEffect(() => void loadBrand(), []);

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

  if (user.must_change_password) return <FirstPassword user={user} onDone={setUser} onLogout={handleLogout} />;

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
      case "accounts": return <Accounts key="accounts" canWrite />;
      case "arrears": return <Accounts key="arrears" canWrite owingOnly />;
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
      case "ai-helper":
        if (currentUser.role === "parent") return <ChildHelper />;
        return currentUser.role === "admin" ? <HelperAdmin /> : <HelperChats isClassTeacher={currentUser.is_class_teacher} />;
      case "notices": return <Notices canWrite={currentUser.role === "admin"} />;
      case "timetable":
        if (currentUser.role === "admin") return <Timetable />;
        return currentUser.role === "teacher" ? <TeacherTimetable /> : <ChildTimetable />;
      case "sms": return <Sms />;
      case "settings":
        return <Settings onRename={(name) => { setUser({ ...currentUser, school_name: name }); void loadBrand(); }} />;
    }
  }

  return (
    <Layout user={user} page={page.id} onLogout={handleLogout} onPassword={() => setOpen("password")} onTwoStep={() => setOpen("two-step")}>
      {showPage(user)}
      {open === "password" && <ChangePassword username={user.username} onClose={() => setOpen(null)} />}
      {open === "two-step" && <TwoStep onClose={() => setOpen(null)} />}
    </Layout>
  );
}
