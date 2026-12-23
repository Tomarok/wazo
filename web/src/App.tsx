import { Suspense, createContext, lazy, useCallback, useContext, useEffect, useState } from "react";
import { type Names, type Session, type User, api } from "./api";
import { language, t } from "./i18n";
import { SignIn } from "./SignIn";
import { Watch } from "./Watch";

// Only the home screen is downloaded at start, the others when they are opened.
const Settings = lazy(() => import("./Settings").then((m) => ({ default: m.Settings })));
const Species = lazy(() => import("./Species").then((m) => ({ default: m.Species })));
const VisitPlayer = lazy(() => import("./VisitPlayer").then((m) => ({ default: m.VisitPlayer })));
const Visits = lazy(() => import("./Visits").then((m) => ({ default: m.Visits })));

type Shared = { user: User; names: Names; nameOf: (species: string | null) => string; version: number; refresh: () => void };
const Context = createContext<Shared>(null!);
export const useWazo = () => useContext(Context);

const PAGES = ["home", "live", "visits", "species", "settings"] as const;
type Page = (typeof PAGES)[number];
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
  const [page, setPage] = useState<Page>("home");
  const [visit, setVisit] = useState<number | null>(null);
  const [names, setNames] = useState<Names>({});
  const [version, setVersion] = useState(0);
  const refresh = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    const follow = () => {
      const [name, id] = readHash();
      if (name === "visit" && Number(id)) return setVisit(Number(id));
      setVisit(null);
      setPage(PAGES.includes(name as Page) ? (name as Page) : "home");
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
    location.hash = page;
  };

  return (
    <Context.Provider value={{ user, names, nameOf, version, refresh }}>
      {page === "home" || page === "live" ? (
        <main className="page still"><Watch live={page === "live"} /></main>
      ) : (
        <main className="page" key={page}>
          <Suspense fallback={<div className="top" />}>
            {page === "visits" && <Visits />}
            {page === "species" && <Species />}
            {page === "settings" && <Settings />}
          </Suspense>
        </main>
      )}
      <Suspense>{visit !== null && <VisitPlayer key={visit} id={visit} close={close} />}</Suspense>
    </Context.Provider>
  );
}
