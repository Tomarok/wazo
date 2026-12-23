import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { type Names, type Session, type User, api } from "./api";
import { language, t } from "./i18n";
import { Icon, type IconName } from "./Icon";
import { Live } from "./Live";
import { Settings } from "./Settings";
import { SignIn } from "./SignIn";
import { Species } from "./Species";
import { VisitDialog } from "./VisitDialog";
import { Visits } from "./Visits";

type Shared = { user: User; names: Names; nameOf: (species: string | null) => string; version: number; refresh: () => void };
const Context = createContext<Shared>(null!);
export const useWazo = () => useContext(Context);

const TABS = ["live", "visits", "species", "settings"] as const;
type Tab = (typeof TABS)[number];
const readHash = () => location.hash.slice(1).split("/");

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [failed, setFailed] = useState(false);
  const load = useCallback(() => {
    setFailed(false);
    api<Session>("session").then(setSession, () => setFailed(true));
  }, []);
  useEffect(() => {
    load();
    window.addEventListener("wazo:signed-out", load);
    return () => window.removeEventListener("wazo:signed-out", load);
  }, [load]);

  if (failed) {
    return (
      <main className="gate">
        <p role="alert">{t("failed")}</p>
        <button className="primary" onClick={load}>{t("retry")}</button>
      </main>
    );
  }
  if (!session) return null;
  if (!session.user) return <SignIn setup={session.setup} done={load} />;
  return <Shell key={session.user.id} user={session.user} />;
}

function Shell({ user }: { user: User }) {
  const [tab, setTab] = useState<Tab>("live");
  const [visit, setVisit] = useState<number | null>(null);
  const [names, setNames] = useState<Names>({});
  const [version, setVersion] = useState(0);
  const refresh = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    const follow = () => {
      const [page, id] = readHash();
      if (page === "visit" && Number(id)) return setVisit(Number(id));
      setVisit(null);
      setTab(TABS.includes(page as Tab) ? (page as Tab) : "live");
    };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  useEffect(() => {
    api<Names>("names").then(setNames, () => null);
  }, [version]);

  const nameOf = useCallback(
    (species: string | null) =>
      species ? (names[species]?.[language] ?? names[species]?.en ?? species) : t("unknown"),
    [names],
  );
  const close = () => {
    location.hash = tab;
  };

  return (
    <Context.Provider value={{ user, names, nameOf, version, refresh }}>
      <div className="shell">
        <nav aria-label="Wazo">
          {TABS.map((name) => (
            <a key={name} href={`#${name}`} aria-current={tab === name ? "page" : undefined}>
              <Icon name={name as IconName} />
              {t(name)}
            </a>
          ))}
        </nav>
        <main className={`page page-${tab}`} key={tab}>
          {tab === "live" && <Live />}
          {tab === "visits" && <Visits />}
          {tab === "species" && <Species />}
          {tab === "settings" && <Settings />}
        </main>
      </div>
      {visit !== null && <VisitDialog key={visit} id={visit} close={close} />}
    </Context.Provider>
  );
}
