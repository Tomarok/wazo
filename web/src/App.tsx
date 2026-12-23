import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { type Names, type Session, type User, api } from "./api";
import { language, t } from "./i18n";
import { Settings } from "./Settings";
import { SignIn } from "./SignIn";
import { Species } from "./Species";
import { VisitPlayer } from "./VisitPlayer";
import { Visits } from "./Visits";
import { Watch } from "./Watch";

type Shared = { user: User; names: Names; nameOf: (species: string | null) => string; version: number; refresh: () => void };
const Context = createContext<Shared>(null!);
export const useWazo = () => useContext(Context);

const PAGES = ["home", "live", "visits", "species", "settings"] as const;
type Page = (typeof PAGES)[number];
const readHash = () => location.hash.slice(1).split("/");
// Screen under the video, kept if the phone reloads the app while a video is open.
const UNDER = "wazo:under";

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
  const [under, setUnder] = useState(() => sessionStorage.getItem(UNDER) ?? "home");
  const [visit, setVisit] = useState<number | null>(null);
  const [names, setNames] = useState<Names>({});
  const [version, setVersion] = useState(0);
  const refresh = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    const follow = () => {
      const [name, id] = readHash();
      if (name === "visit" && Number(id)) return setVisit(Number(id));
      const next = PAGES.includes(name as Page) ? location.hash.slice(1) : "home";
      sessionStorage.setItem(UNDER, next);
      setVisit(null);
      setUnder(next);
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
    location.hash = under;
  };
  const [page, detail] = under.split("/");

  return (
    <Context.Provider value={{ user, names, nameOf, version, refresh }}>
      {page === "home" || page === "live" ? (
        <main className="page still"><Watch live={page === "live"} /></main>
      ) : (
        <main className="page" key={page}>
          {page === "visits" && <Visits />}
          {page === "species" && <Species open={detail ? decodeURIComponent(detail) : null} />}
          {page === "settings" && <Settings />}
        </main>
      )}
      {visit !== null && <VisitPlayer key={visit} id={visit} close={close} />}
    </Context.Provider>
  );
}
