import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { type Names, type Session, type User, api } from "./api";
import { language, t } from "./i18n";
import { go } from "./navigation";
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
const readScreen = () => {
  const [name, id] = readHash();
  if (name === "visit" && Number(id)) return { visit: Number(id), under: sessionStorage.getItem(UNDER) ?? "home" };
  const under = PAGES.includes(name as Page) ? location.hash.slice(1) : "home";
  sessionStorage.setItem(UNDER, under);
  return { visit: null, under };
};

// Bird names of the last session, so that Latin names never flash before the real ones.
const NAMES = "wazo:names";
const savedNames = (): Names | null => {
  try {
    return JSON.parse(localStorage.getItem(NAMES) ?? "null");
  } catch {
    return null;
  }
};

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

const NO_NAMES: Names = {};

function Shell({ user }: { user: User }) {
  const [{ visit, under }, setScreen] = useState(readScreen);
  const [known, setKnown] = useState(savedNames);
  const names = known ?? NO_NAMES;
  const [version, setVersion] = useState(0);
  const refresh = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    const follow = () => setScreen(readScreen());
    window.addEventListener("popstate", follow);
    return () => window.removeEventListener("popstate", follow);
  }, []);
  useEffect(() => {
    api<Names>("names").then(
      (fresh) => {
        setKnown(fresh);
        try {
          localStorage.setItem(NAMES, JSON.stringify(fresh));
        } catch {
          // Storage may be full or blocked: the names are fetched again next time.
        }
      },
      () => setKnown((old) => old ?? NO_NAMES),
    );
  }, [version]);

  const nameOf = useCallback(
    (species: string | null) =>
      species ? (names[species]?.[language] ?? names[species]?.en ?? species) : t("unknown"),
    [names],
  );
  const close = () => {
    go(under, true);
  };
  const [page, detail] = under.split("/");
  if (!known) return null;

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
