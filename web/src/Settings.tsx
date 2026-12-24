import { type FormEvent, type ReactNode, useCallback, useEffect, useState } from "react";
import { ApiError, type Preferences, type Settings as Values, type User, api } from "./api";
import { useWazo } from "./App";
import { type Language, language, setLanguage, t } from "./i18n";
import { Top } from "./Top";

const size = (bytes: number) =>
  `${(bytes / 1e9).toLocaleString(language, { maximumFractionDigits: 1 })} ${language === "fr" ? "Go" : "GB"}`;

const Panel = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="panel"><h2>{title}</h2>{children}</section>
);

export function Settings() {
  const { user } = useWazo();
  const [values, setValues] = useState<Values | null>(null);
  const load = useCallback(() => {
    if (user.role === "admin") api<Values>("settings").then(setValues, () => null);
  }, [user.role]);
  useEffect(load, [load]);

  return (
    <>
      <Top title={t("settings")} />
      <div className="content">
      <div className="panels">
        {values && <Camera values={values} reload={load} />}
        {values && <Region values={values} reload={load} />}
        {values && <Online values={values} reload={load} />}
        <Notifications />
        {values && <Storage values={values} reload={load} />}
        {user.role === "admin" && <Accounts />}
        <Panel title={user.name}>
          <label>
            {t("language")}
            <select value={language} onChange={(e) => setLanguage(e.target.value as Language)}>
              <option value="fr">Français</option>
              <option value="en">English</option>
            </select>
          </label>
          <button className="secondary" onClick={() => api("logout", "POST").finally(() => location.reload())}>{t("signOut")}</button>
        </Panel>
      </div>
      </div>
    </>
  );
}

type Props = { values: Values; reload: () => void };
type Probe = { ok: boolean; width?: number; height?: number; audio?: boolean; error?: string };

function Camera({ values, reload }: Props) {
  const [url, setUrl] = useState("");
  const [message, setMessage] = useState("");
  async function run(save: boolean) {
    setMessage(t("testing"));
    try {
      if (save) {
        await api("camera", "PUT", { url });
        setUrl("");
        setMessage(t("saved"));
        reload();
        return;
      }
      const probe = await api<Probe>("camera/test", "POST", { url });
      setMessage(probe.ok ? `${t("cameraOk")} : ${probe.width} × ${probe.height}, ${t(probe.audio ? "withSound" : "noSound")}` : `${t("cameraKo")} : ${probe.error}`);
    } catch {
      setMessage(t("failed"));
    }
  }
  return (
    <Panel title={t("camera")}>
      {values.camera && <p className="value">{values.camera}</p>}
      {values.camera_error && <p role="alert">{values.camera_error}</p>}
      <form onSubmit={(e) => { e.preventDefault(); run(true); }}>
        <label>
          {t("cameraUrl")}
          <input required type="url" pattern="rtsps?://.+" autoCapitalize="none" autoComplete="off" spellCheck={false} value={url} onChange={(e) => setUrl(e.target.value)} />
          <small>{t("cameraHelp")}</small>
        </label>
        <div className="row">
          <button type="button" className="secondary" disabled={!url} onClick={() => run(false)}>{t("test")}</button>
          <button className="primary" disabled={!url}>{t("save")}</button>
        </div>
        <p role="status">{message}</p>
      </form>
    </Panel>
  );
}

function Region({ values, reload }: Props) {
  const { refresh } = useWazo();
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<{ id: number; name: string }[]>([]);
  const [message, setMessage] = useState("");
  const [score, setScore] = useState(values.min_score);
  async function search(event: FormEvent) {
    event.preventDefault();
    setMessage(t("loading"));
    try {
      setFound(await api(`regions?q=${encodeURIComponent(query)}`));
      setMessage("");
    } catch {
      setMessage(t("failed"));
    }
  }
  async function choose(region: { id: number; name: string }) {
    setMessage(t("loading"));
    try {
      const { species, name } = await api<{ species: number; name: string }>("region", "PUT", region);
      setFound([]);
      setQuery("");
      setMessage(`${species} ${t("regionDone")} (${name})`);
      reload();
      refresh();
    } catch (cause) {
      setMessage(t(cause instanceof ApiError && cause.status === 422 ? "regionPoor" : "failed"));
    }
  }
  const saveScore = () => api("settings", "PUT", { min_score: score }).catch(() => setMessage(t("failed")));
  return (
    <Panel title={t("region")}>
      <p>{t("regionHelp")}</p>
      {values.region && <p className="value">{values.region.name}</p>}
      <form className="row" onSubmit={search}>
        <input required minLength={2} aria-label={t("regionSearch")} placeholder={t("regionSearch")} value={query} onChange={(e) => setQuery(e.target.value)} />
        <button className="secondary">{t("search")}</button>
      </form>
      <div className="choices">{found.map((region) => <button key={region.id} onClick={() => choose(region)}>{region.name}</button>)}</div>
      <p role="status">{message}</p>
      <label>
        {t("minScore")} : {Math.round(score * 100)} %
        <input type="range" min="0.2" max="0.95" step="0.05" value={score} onChange={(e) => setScore(Number(e.target.value))} onPointerUp={saveScore} onKeyUp={saveScore} />
        <small>{t("minScoreHelp")}</small>
      </label>
    </Panel>
  );
}

function Online({ values, reload }: Props) {
  const [key, setKey] = useState("");
  const [message, setMessage] = useState("");
  async function save(next: string) {
    setMessage(t("testing"));
    try {
      await api("groq", "PUT", { key: next.trim() });
      setKey("");
      setMessage(t("saved"));
      reload();
    } catch (cause) {
      setMessage(t(cause instanceof ApiError && cause.status === 422 ? "groqRefused" : "failed"));
    }
  }
  return (
    <Panel title={t("groq")}>
      <p>{t("groqHelp")}</p>
      {values.groq && <p className="value">{t("groqOn")}</p>}
      <form onSubmit={(e) => { e.preventDefault(); save(key); }}>
        <label>
          {t("groqKey")}
          <input required type="password" autoComplete="off" autoCapitalize="none" spellCheck={false} value={key} onChange={(e) => setKey(e.target.value)} />
          <small>{t("groqKeyHelp")}</small>
        </label>
        <div className="row">
          {values.groq && <button type="button" className="secondary" onClick={() => save("")}>{t("groqOff")}</button>}
          <button className="primary" disabled={!key.trim()}>{t("save")}</button>
        </div>
        <p role="status">{message}</p>
      </form>
    </Panel>
  );
}

function Storage({ values, reload }: Props) {
  const { refresh } = useWazo();
  const [days, setDays] = useState(String(values.retention_days ?? ""));
  const [disk, setDisk] = useState(String(values.max_gigabytes ?? ""));
  const [message, setMessage] = useState("");
  async function save(event: FormEvent) {
    event.preventDefault();
    const body = { retention_days: days ? Number(days) : null, max_gigabytes: disk ? Number(disk) : null };
    try {
      const preview = await api<{ visits: number; freed_bytes: number }>("settings/preview", "POST", body);
      if (preview.visits && !confirm(`${preview.visits} ${t("willDelete")} (${size(preview.freed_bytes)})`)) return;
      await api("settings", "PUT", body);
      setMessage(t("saved"));
      reload();
      refresh();
    } catch {
      setMessage(t("failed"));
    }
  }
  return (
    <Panel title={t("storage")}>
      <p className="value">{size(values.used_bytes)} {t("used")}</p>
      <form onSubmit={save}>
        <label>
          {t("keepDays")} ({t("days")})
          <input type="number" inputMode="numeric" min="1" max="36500" placeholder={t("forever")} value={days} onChange={(e) => setDays(e.target.value)} />
        </label>
        <label>
          {t("maxDisk")}
          <input type="number" inputMode="decimal" min="0.5" step="0.5" placeholder={t("noLimit")} value={disk} onChange={(e) => setDisk(e.target.value)} />
        </label>
        <p>{t("favoritesKept")}</p>
        <button className="primary">{t("save")}</button>
        <p role="status">{message}</p>
      </form>
    </Panel>
  );
}

const MODES = { never: "never", new_species: "new_species", selected: "selected", all: "every" } as const;

function decodeKey(key: string) {
  const text = atob(key.replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(text, (char) => char.charCodeAt(0));
}

function Notifications() {
  const { names, nameOf } = useWazo();
  const [preferences, setPreferences] = useState<Preferences | null>(null);
  const [key, setKey] = useState("");
  const [enabled, setEnabled] = useState(false);
  const [message, setMessage] = useState("");
  const supported = "PushManager" in window && "serviceWorker" in navigator;

  useEffect(() => {
    api<{ preferences: Preferences; public_key: string }>("notifications").then((data) => {
      setPreferences(data.preferences);
      setKey(data.public_key);
    }, () => null);
    if (supported) {
      navigator.serviceWorker.ready.then((r) => r.pushManager.getSubscription()).then((s) => setEnabled(!!s), () => null);
    }
  }, [supported]);

  if (!preferences) return null;
  const change = (update: Partial<Preferences>) => {
    const next = { ...preferences, ...update, language };
    setPreferences(next);
    api("notifications", "PUT", next).then(() => setMessage(t("saved")), () => setMessage(t("failed")));
  };
  async function enable() {
    if ((await Notification.requestPermission()) !== "granted") return setMessage(t("pushDenied"));
    try {
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: decodeKey(key) });
      await api("notifications/subscribe", "POST", subscription.toJSON());
      await api("notifications", "PUT", { ...preferences, language });
      setEnabled(true);
      setMessage("");
    } catch {
      setMessage(t("failed"));
    }
  }
  const test = () =>
    api<{ sent: number }>("notifications/test", "POST").then(({ sent }) => setMessage(t(sent ? "testSent" : "testFailed")), () => setMessage(t("failed")));

  return (
    <Panel title={t("notifications")}>
      <div className="choices">
        {(Object.keys(MODES) as Preferences["mode"][]).map((mode) => (
          <button key={mode} aria-pressed={preferences.mode === mode} onClick={() => change({ mode })}>{t(MODES[mode])}</button>
        ))}
      </div>
      {preferences.mode === "selected" && (
        <>
          <select aria-label={t("searchBird")} value="" onChange={(e) => change({ species: [...preferences.species, e.target.value] })}>
            <option value="">{t("searchBird")}</option>
            {Object.keys(names).filter((s) => !preferences.species.includes(s)).sort((a, b) => nameOf(a).localeCompare(nameOf(b))).map((s) => <option key={s} value={s}>{nameOf(s)}</option>)}
          </select>
          <div className="choices">
            {preferences.species.map((s) => <button key={s} aria-pressed onClick={() => change({ species: preferences.species.filter((x) => x !== s) })}>{nameOf(s)}</button>)}
          </div>
        </>
      )}
      <div className="row">
        <label>{t("quiet")}<input type="time" value={preferences.quiet_from ?? ""} onChange={(e) => change({ quiet_from: e.target.value || null })} /></label>
        <label>{t("to")}<input type="time" value={preferences.quiet_to ?? ""} onChange={(e) => change({ quiet_to: e.target.value || null })} /></label>
      </div>
      <label>{t("gap")}<input type="number" inputMode="numeric" min="0" max="1440" value={preferences.min_gap_minutes} onChange={(e) => change({ min_gap_minutes: Math.min(1440, Math.max(0, Math.round(Number(e.target.value)))) })} /></label>
      {supported && !enabled && <button className="primary" onClick={enable}>{t("enable")}</button>}
      {supported && enabled && <button className="secondary" onClick={test}>{t("sendTest")}</button>}
      {!supported && <p>{t("pushHelp")}</p>}
      <p role="status">{message}</p>
    </Panel>
  );
}

function Accounts() {
  const { user } = useWazo();
  const [users, setUsers] = useState<User[]>([]);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<User["role"]>("viewer");
  const [message, setMessage] = useState("");
  const load = () => { api<User[]>("users").then(setUsers, () => null); };
  useEffect(load, []);
  async function add(event: FormEvent) {
    event.preventDefault();
    try {
      await api("users", "POST", { name, password, role });
      setName("");
      setPassword("");
      setMessage("");
      load();
    } catch (cause) {
      setMessage(cause instanceof ApiError && cause.status === 409 ? t("nameTaken") : t("failed"));
    }
  }
  async function remove(other: User) {
    if (!confirm(`${t("deleteUserSure")} ${other.name} ?`)) return;
    await api(`users/${other.id}`, "DELETE").catch(() => setMessage(t("failed")));
    load();
  }
  return (
    <Panel title={t("accounts")}>
      <ul>
        {users.map((other) => (
          <li key={other.id}>
            <span><strong>{other.name}</strong> {t(other.role)}</span>
            {other.id !== user.id && <button className="secondary" onClick={() => remove(other)}>{t("deleteUser")}</button>}
          </li>
        ))}
      </ul>
      <form onSubmit={add}>
        <label>{t("name")}<input required maxLength={40} autoComplete="off" value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label>{t("password")}<input required type="password" minLength={10} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /><small>{t("passwordHelp")}</small></label>
        <select aria-label={t("accounts")} value={role} onChange={(e) => setRole(e.target.value as User["role"])}>
          <option value="viewer">{t("viewer")}</option>
          <option value="admin">{t("admin")}</option>
        </select>
        <button className="primary">{t("add")}</button>
        <p role="status">{message}</p>
      </form>
    </Panel>
  );
}
