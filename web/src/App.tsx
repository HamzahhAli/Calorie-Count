import { useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";
import { takeOAuthResult } from "./fitness";
import AuthScreen from "./components/AuthScreen";
import HistoryScreen from "./components/HistoryScreen";
import SettingsScreen from "./components/SettingsScreen";
import TodayScreen from "./components/TodayScreen";
import ThemeToggle from "./components/ThemeToggle";
import { applyTheme, getTheme, saveTheme, type Theme } from "./theme";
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
  const [theme, setThemeState] = useState<Theme>(getTheme);

  useEffect(() => applyTheme(theme), [theme]);

  const setTheme = (next: Theme) => {
    saveTheme(next);
    setThemeState(next);
  };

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

  if (checking)
    return (
      <div className="center">
        <span className="spinner large" aria-label="Loading" />
      </div>
    );
  if (!user)
    return (
      <AuthScreen
        theme={theme}
        onThemeChange={setTheme}
        onAuthed={(token, authedUser) => {
          setToken(token);
          setUser(authedUser);
        }}
      />
    );

  return (
    <div className="app">
      <header className="topbar">
        <div className="greeting">
          <span className="eyebrow">{todayLabel()}</span>
          <span className="greeting-line">
            {greeting()}, {user.username}.
          </span>
        </div>
        <div className="topbar-actions">
          <nav className="tabs" aria-label="Sections">
            {TABS.map((t) => (
              <button
                key={t.id}
                className={tab === t.id ? "active" : ""}
                aria-current={tab === t.id ? "page" : undefined}
                onClick={() => setTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </nav>
          <ThemeToggle theme={theme} onChange={setTheme} />
        </div>
      </header>
      <main>
        {tab === "today" && <TodayScreen onOpenSettings={() => setTab("settings")} />}
        {tab === "history" && <HistoryScreen />}
        {tab === "settings" && (
          <SettingsScreen
            user={user}
            onSignOut={signOut}
            oauthNotice={oauthNotice}
            theme={theme}
            onThemeChange={setTheme}
          />
        )}
      </main>
    </div>
  );
}

function greeting(now = new Date()): string {
  const hour = now.getHours();
  if (hour < 5) return "Good evening";
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function todayLabel(now = new Date()): string {
  return now.toLocaleDateString([], { weekday: "long", month: "short", day: "numeric" });
}
