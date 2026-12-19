import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import type { Integration } from "../types";
import AppLogo from "./AppLogos";

interface Props {
  /** Result of a sign-in redirect, shown once. */
  notice?: { connected?: string; error?: string } | null;
}

const DESCRIPTIONS: Record<string, string> = {
  strava: "Runs, rides, swims and gym sessions you record on Strava or a watch that syncs to it.",
  google_health: "Fitbit and Pixel Watch workouts and daily steps, through the Google Health API.",
  apple_health: "Apple Watch and Fitness app workouts and steps. Apple keeps Health data on your iPhone, so it syncs from the Calorie Count iPhone app.",
  health_connect: "Samsung Health, Google Fit and other Android apps. Syncs from an Android app through Health Connect.",
};

const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "never");

export default function ConnectedApps({ notice }: Props) {
  const [apps, setApps] = useState<Integration[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api
      .integrations()
      .then(setApps)
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(load, [load]);

  useEffect(() => {
    if (notice?.error) setError(notice.error);
    else if (notice?.connected) setMessage("Connected. Your last 30 days of workouts were imported.");
  }, [notice]);

  const run = async (provider: string, action: () => Promise<string | void>) => {
    setBusy(provider);
    setMessage("");
    setError("");
    try {
      const text = await action();
      if (text) setMessage(text);
      load();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const connect = (app: Integration) =>
    run(app.provider, async () => {
      const { authorize_url } = await api.connectIntegration(app.provider);
      window.location.assign(authorize_url);
    });

  const sync = (app: Integration) =>
    run(app.provider, async () => {
      const result = await api.syncIntegration(app.provider);
      return `${app.name}: ${result.created} new, ${result.updated} updated workouts${
        result.step_days ? `, steps for ${result.step_days} days` : ""
      }.`;
    });

  const disconnect = (app: Integration) => {
    if (!window.confirm(`Disconnect ${app.name}? Workouts imported from it will be removed.`)) return;
    run(app.provider, async () => {
      await api.disconnectIntegration(app.provider);
      return `${app.name} disconnected.`;
    });
  };

  return (
    <section className="card stack">
      <h2 className="eyebrow">Connected apps</h2>
      {message && <p className="success">{message}</p>}
      {error && <p className="error">{error}</p>}
      <ul className="apps">
        {apps.map((app) => (
          <li key={app.provider}>
            <AppLogo provider={app.provider} />
            <div className="app-info">
              <div className="entry-name">{app.name}</div>
              <div className="muted small">{DESCRIPTIONS[app.provider]}</div>
              {app.connected && <div className="muted small">Last synced {when(app.last_synced_at)}</div>}
              {app.kind === "oauth" && !app.configured && (
                <div className="muted small">Not set up on this server yet (needs API keys in .env).</div>
              )}
            </div>
            <div className="app-actions">
              {app.kind === "oauth" && !app.connected && (
                <button
                  className="connect"
                  disabled={!app.configured || busy !== null}
                  onClick={() => connect(app)}
                  aria-label={`Connect ${app.name}`}
                >
                  <AppLogo provider={app.provider} size={20} />
                  Connect
                </button>
              )}
              {app.kind === "oauth" && app.connected && (
                <button className="ghost" disabled={busy !== null} onClick={() => sync(app)}>
                  {busy === app.provider ? "Syncing…" : "Sync now"}
                </button>
              )}
              {app.connected && (
                <button className="link" disabled={busy !== null} onClick={() => disconnect(app)}>
                  Disconnect
                </button>
              )}
              {app.kind === "device" && !app.connected && <span className="muted small">From the phone app</span>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
