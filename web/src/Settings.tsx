import { type FormEvent, type ReactNode, useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { ApiError, type Preferences, type Settings as Values, type Status, type User, api } from "./api";
import { useWazo } from "./App";
import { CameraForm } from "./CameraForm";
import { Password } from "./Gate";
import { type Language, count, language, setLanguage, t } from "./i18n";
import { Icon, type IconName } from "./Icon";
import { RegionCard, RegionPicker } from "./RegionPicker";
import { Top } from "./Top";

const size = (bytes: number) =>
  `${(bytes / 1e9).toLocaleString(language, { maximumFractionDigits: 1 })} ${t("gigabytes")}`;

const wideScreen = matchMedia("(min-width: 700px)");
const watchWidth = (changed: () => void) => {
  wideScreen.addEventListener("change", changed);
  return () => wideScreen.removeEventListener("change", changed);
};

type Section = { id: string; icon: IconName; title: string; value: string; content: ReactNode };

/** A list of subjects with their current value. On a wide screen the open one stays beside it. */
export function Settings({ open }: { open: string | null }) {
  const { user, version } = useWazo();
  const admin = user.role === "admin";
  const wide = useSyncExternalStore(watchWidth, () => wideScreen.matches);
  const [values, setValues] = useState<Values | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [preferences, setPreferences] = useState<Preferences | null>(null);
  const [pushKey, setPushKey] = useState("");
  const body = useRef<HTMLDivElement>(null);

  const load = useCallback(() => {
    api<{ preferences: Preferences; public_key: string }>("notifications").then((data) => {
      setPreferences(data.preferences);
      setPushKey(data.public_key);
    }, () => null);
    if (!admin) return;
    api<Values>("settings").then(setValues, () => null);
    api<Status>("status").then(setStatus, () => null);
    api<User[]>("users").then(setUsers, () => null);
  }, [admin]);
  useEffect(load, [load, version]);
  useEffect(() => {
    body.current?.closest(".page")?.scrollTo(0, 0);
  }, [open]);

  const sections: Section[] = [];
  if (admin && values && status) {
    sections.push(
      { id: "camera", icon: "camera", title: t("camera"), value: t(!status.configured ? "noCamera" : status.online ? "online" : "offline"), content: <Camera values={values} status={status} reload={load} /> },
      { id: "region", icon: "pin", title: t("region"), value: values.region?.name ?? t("noRegion"), content: <Region values={values} reload={load} /> },
    );
  }
  if (preferences) {
    sections.push({ id: "notifications", icon: "bell", title: t("notifications"), value: t(MODES[preferences.mode]), content: <Notifications preferences={preferences} setPreferences={setPreferences} pushKey={pushKey} /> });
  }
  if (admin && values) {
    sections.push(
      { id: "storage", icon: "disk", title: t("storage"), value: `${keep(values.retention_days)}, ${size(values.used_bytes)} ${t("used")}`, content: <Storage values={values} reload={load} /> },
      { id: "accounts", icon: "people", title: t("accounts"), value: count(users.length, "accountOne", "accountMany"), content: <Accounts users={users} reload={load} /> },
    );
  }
  sections.push({ id: "me", icon: "person", title: t("myAccount"), value: user.name, content: <Me /> });

  const ready = preferences && (!admin || (values && status));
  if (!ready) return <><Top title={t("settings")} /><div className="content" /></>;
  const current = sections.find((section) => section.id === open) ?? (wide ? sections[0] : null);
  const alone = !wide && current;
  return (
    <>
      <Top title={alone ? current.title : t("settings")} back={alone ? "#settings" : undefined} />
      <div className="content settings" ref={body}>
        {!alone && (
          <nav aria-label={t("settings")}>
            {sections.map(({ id, icon, title, value }) => (
              <a key={id} href={`#settings/${id}`} aria-current={wide && current?.id === id ? "page" : undefined}>
                <span className="badge"><Icon name={icon} /></span>
                <span><strong>{title}</strong><small>{value}</small></span>
                <Icon name="next" />
              </a>
            ))}
          </nav>
        )}
        {current && (
          <section className="subject" key={current.id}>
            {wide && <h2>{current.title}</h2>}
            {current.content}
          </section>
        )}
      </div>
    </>
  );
}

type Props = { values: Values; reload: () => void };

function Camera({ values, status, reload }: Props & { status: Status }) {
  const { refresh } = useWazo();
  const [editing, setEditing] = useState(!status.configured);
  // The engine needs a moment to connect to the new camera.
  const saved = () => {
    reload();
    setTimeout(refresh, 6000);
  };
  return (
    <>
      {values.camera && (
        <div className="fact">
          <strong>{t(status.online ? "online" : "offline")}</strong>
          <small>{values.camera}</small>
          {values.camera_error && <p role="alert">{values.camera_error}</p>}
        </div>
      )}
      {editing ? <CameraForm saved={saved} /> : <button className="secondary" onClick={() => setEditing(true)}>{t("changeCamera")}</button>}
    </>
  );
}

function Region({ values, reload }: Props) {
  const { refresh } = useWazo();
  const [editing, setEditing] = useState(!values.region);
  const [score, setScore] = useState(values.min_score);
  const [message, setMessage] = useState("");
  const saveScore = () => api("settings", "PUT", { min_score: score }).then(() => setMessage(t("saved")), () => setMessage(t("failed")));
  const chosen = () => {
    setEditing(false);
    reload();
    refresh();
  };
  return (
    <>
      {values.region && !editing && (
        <>
          <RegionCard region={values.region} />
          <button className="secondary" onClick={() => setEditing(true)}>{t("otherTown")}</button>
        </>
      )}
      {editing && (
        <>
          <p>{t("regionHelp")}</p>
          <RegionPicker chosen={chosen} />
          {values.region && <button className="quiet" onClick={() => setEditing(false)}>{t("cancel")}</button>}
        </>
      )}
      <label className="apart">
        <span className="split">{t("minScore")}<output>{Math.round(score * 100)} %</output></span>
        <input type="range" min="0.2" max="0.95" step="0.05" value={score} onChange={(e) => setScore(Number(e.target.value))} onPointerUp={saveScore} onKeyUp={saveScore} />
        <small>{t("minScoreHelp")}</small>
      </label>
      <p role="status">{message}</p>
    </>
  );
}

const keep = (days: number | null) =>
  days === null ? t("forever") : days === 365 ? t("oneYear") : count(days, "dayUnit", "days");
/** Usual values, plus the one in use if it is another. */
const withCurrent = (usual: number[], current: number | null) =>
  current === null || usual.includes(current) ? usual : [...usual, current].sort((a, b) => a - b);

function Storage({ values, reload }: Props) {
  const { refresh } = useWazo();
  const [message, setMessage] = useState("");
  async function save(change: Partial<Pick<Values, "retention_days" | "max_gigabytes">>) {
    const body = { retention_days: values.retention_days, max_gigabytes: values.max_gigabytes, ...change };
    setMessage("");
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
    <>
      <div className="fact"><strong>{size(values.used_bytes)}</strong><small>{t("usedNow")}</small></div>
      <h3>{t("keepDays")}</h3>
      <div className="choices">
        {[...withCurrent([7, 30, 90, 365], values.retention_days), null].map((days) => (
          <button key={days} aria-pressed={values.retention_days === days} onClick={() => save({ retention_days: days })}>{keep(days)}</button>
        ))}
      </div>
      <h3>{t("maxDisk")}</h3>
      <div className="choices">
        {[...withCurrent([10, 50, 100, 250], values.max_gigabytes), null].map((space) => (
          <button key={space} aria-pressed={values.max_gigabytes === space} onClick={() => save({ max_gigabytes: space })}>{space === null ? t("noLimit") : `${space} ${t("gigabytes")}`}</button>
        ))}
      </div>
      <p>{t("favoritesKept")}</p>
      <p role="status">{message}</p>
    </>
  );
}

const MODES = { never: "never", new_species: "new_species", selected: "selected", all: "every" } as const;

function decodeKey(key: string) {
  const text = atob(key.replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(text, (char) => char.charCodeAt(0));
}

type NotificationProps = { preferences: Preferences; setPreferences: (next: Preferences) => void; pushKey: string };

function Notifications({ preferences, setPreferences, pushKey }: NotificationProps) {
  const { names, nameOf } = useWazo();
  const [enabled, setEnabled] = useState(false);
  const [message, setMessage] = useState("");
  const supported = "PushManager" in window && "serviceWorker" in navigator;

  useEffect(() => {
    if (supported) {
      navigator.serviceWorker.ready.then((r) => r.pushManager.getSubscription()).then((s) => setEnabled(!!s), () => null);
    }
  }, [supported]);

  const change = (update: Partial<Preferences>) => {
    const next = { ...preferences, ...update, language };
    setPreferences(next);
    api("notifications", "PUT", next).then(() => setMessage(t("saved")), () => setMessage(t("failed")));
  };
  async function enable() {
    if ((await Notification.requestPermission()) !== "granted") return setMessage(t("pushDenied"));
    try {
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: decodeKey(pushKey) });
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
    <>
      {!supported && <p className="note">{t("pushHelp")}</p>}
      {supported && !enabled && <button className="primary" onClick={enable}>{t("enable")}</button>}
      <h3>{t("notifyMe")}</h3>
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
      {preferences.mode !== "never" && (
        <>
          <h3>{t("quietHours")}</h3>
          <div className="row">
            <label>{t("from")}<input type="time" value={preferences.quiet_from ?? ""} onChange={(e) => change({ quiet_from: e.target.value || null })} /></label>
            <label>{t("until")}<input type="time" value={preferences.quiet_to ?? ""} onChange={(e) => change({ quiet_to: e.target.value || null })} /></label>
          </div>
          <label>{t("gap")}<input type="number" inputMode="numeric" min="0" max="1440" value={preferences.min_gap_minutes} onChange={(e) => change({ min_gap_minutes: Math.min(1440, Math.max(0, Math.round(Number(e.target.value)))) })} /></label>
        </>
      )}
      {supported && enabled && <button className="secondary" onClick={test}>{t("sendTest")}</button>}
      <p role="status">{message}</p>
    </>
  );
}

function Accounts({ users, reload }: { users: User[]; reload: () => void }) {
  const { user } = useWazo();
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<User["role"]>("viewer");
  const [code, setCode] = useState<{ id: number; code: string } | null>(null);
  const [message, setMessage] = useState("");
  async function add(event: FormEvent) {
    event.preventDefault();
    try {
      await api("users", "POST", { name, password, role });
      setName("");
      setPassword("");
      setMessage("");
      setAdding(false);
      reload();
    } catch (cause) {
      setMessage(cause instanceof ApiError && cause.status === 409 ? t("nameTaken") : t("failed"));
    }
  }
  async function remove(other: User) {
    if (!confirm(`${t("deleteUserSure")} ${other.name} ?`)) return;
    await api(`users/${other.id}`, "DELETE").catch(() => setMessage(t("failed")));
    reload();
  }
  const reset = (other: User) =>
    api<{ code: string }>(`users/${other.id}/reset`, "POST").then((made) => setCode({ id: other.id, code: made.code }), () => setMessage(t("failed")));
  return (
    <>
      <ul className="people">
        {users.map((other) => (
          <li key={other.id}>
            <strong>{other.name}</strong>
            <small>{t(other.role)}</small>
            {other.id !== user.id && (
              <div className="choices">
                <button onClick={() => reset(other)}>{t("newPassword")}</button>
                <button onClick={() => remove(other)}>{t("deleteUser")}</button>
              </div>
            )}
            {code?.id === other.id && <div className="fact"><strong className="code">{code.code}</strong><small>{t("giveCode")}</small></div>}
          </li>
        ))}
      </ul>
      {adding ? (
        <form onSubmit={add}>
          <h3>{t("addAccount")}</h3>
          <label>{t("name")}<input required maxLength={40} autoComplete="off" value={name} onChange={(e) => setName(e.target.value)} /></label>
          <Password label={t("password")} help={t("passwordHelp")} minLength={10} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          <div className="segments" role="group" aria-label={t("accounts")}>
            {(["viewer", "admin"] as const).map((value) => <button key={value} type="button" aria-pressed={role === value} onClick={() => setRole(value)}>{t(value)}</button>)}
          </div>
          <button className="primary">{t("add")}</button>
          <button type="button" className="quiet" onClick={() => { setAdding(false); setMessage(""); }}>{t("cancel")}</button>
        </form>
      ) : (
        <button className="secondary" onClick={() => setAdding(true)}>{t("addAccount")}</button>
      )}
      <p role="status">{message}</p>
    </>
  );
}

function Me() {
  const { user } = useWazo();
  const [changing, setChanging] = useState(false);
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  async function save(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api("password", "PUT", { current, password });
      setCurrent("");
      setPassword("");
      setChanging(false);
      setMessage(t("passwordChanged"));
    } catch (cause) {
      const status = cause instanceof ApiError ? cause.status : 0;
      setError(t(status === 403 ? "wrongCurrent" : status === 429 ? "throttled" : "failed"));
    }
  }
  return (
    <>
      <div className="fact"><strong>{user.name}</strong><small>{t(user.role)}</small></div>
      {changing ? (
        <form onSubmit={save}>
          <input hidden readOnly autoComplete="username" value={user.name} />
          <Password label={t("currentPassword")} autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
          <Password label={t("newPassword")} help={t("passwordHelp")} minLength={10} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          {error && <p role="alert">{error}</p>}
          <button className="primary">{t("save")}</button>
          <button type="button" className="quiet" onClick={() => { setChanging(false); setError(""); }}>{t("cancel")}</button>
        </form>
      ) : (
        <button className="secondary" onClick={() => { setChanging(true); setMessage(""); }}>{t("changePassword")}</button>
      )}
      <p role="status">{message}</p>
      <h3>{t("language")}</h3>
      <div className="segments" role="group" aria-label={t("language")}>
        {([["fr", "Français"], ["en", "English"]] as [Language, string][]).map(([value, label]) => <button key={value} aria-pressed={language === value} onClick={() => setLanguage(value)}>{label}</button>)}
      </div>
      <button className="secondary apart" onClick={() => api("logout", "POST").finally(() => location.reload())}>{t("signOut")}</button>
    </>
  );
}
