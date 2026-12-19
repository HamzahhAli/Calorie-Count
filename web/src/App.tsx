import { useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";
import { takeOAuthResult } from "./fitness";
import AuthScreen from "./components/AuthScreen";
import HistoryScreen from "./components/HistoryScreen";
import SettingsScreen from "./components/SettingsScreen";
import TodayScreen from "./components/TodayScreen";
import type { User } from "./types";

type Tab = "today" | "history" | "settings";

const TABS: { id: Tab; label: string }[] = [
  { id: "today", label: "Log" },
  { id: "history", label: "History" },
  { id: "settings", label: "Settings" },
];

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(Boolean(getToken()));
  // Coming back from a fitness app sign-in lands on Settings with the result.
  const [oauthNotice] = useState(() => takeOAuthResult());
  const [tab, setTab] = useState<Tab>(oauthNotice ? "settings" : "today");

  useEffect(() => {
    if (!getToken()) return;
    api
      .me()
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setChecking(false));
  }, []);

  const signOut = async () => {
    await api.logout().catch(() => undefined);
    setToken(null);
    setUser(null);
    setTab("today");
  };

  if (checking) return <div className="center muted">Loading…</div>;
  if (!user)
    return (
      <AuthScreen
        onAuthed={(token, authedUser) => {
          setToken(token);
          setUser(authedUser);
        }}
      />
    );

  return (
    <div className="app">
      <header className="topbar">
        <h1>Calorie Count</h1>
        <nav className="tabs" aria-label="Sections">
          {TABS.map((t) => (
            <button key={t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>
              {t.label}
            </button>
          ))}
        </nav>
      </header>
      <main>
        {tab === "today" && <TodayScreen onOpenSettings={() => setTab("settings")} />}
        {tab === "history" && <HistoryScreen />}
        {tab === "settings" && <SettingsScreen user={user} onSignOut={signOut} oauthNotice={oauthNotice} />}
      </main>
    </div>
  );
}
