import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { type Names, type Session, type User, api } from "./api";
import { Gate } from "./Gate";
import { language, t } from "./i18n";
import { go } from "./navigation";
import { Settings } from "./Settings";
import { Setup, setupPending } from "./Setup";
import { Reset, SignIn } from "./SignIn";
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

const FORGOT = "reset";
/** Code of a "new password" link, empty when the screen was opened by hand. */
const readReset = () => (readHash()[0] === FORGOT ? (readHash()[1] ?? "") : null);

export function App() {
  const [reset, setReset] = useState(readReset);
  useEffect(() => {
    const follow = () => setReset(readReset());
    window.addEventListener("popstate", follow);
    return () => window.removeEventListener("popstate", follow);
  }, []);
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
      <Gate>
        <h1>{t("unreachable")}</h1>
        <p>{t("unreachableHelp")}</p>
        <button className="primary" onClick={load}>{t("retry")}</button>
      </Gate>
    );
  }
  if (!session) return null;
  if (session.setup || (session.user?.role === "admin" && setupPending())) {
    return <Setup fresh={session.setup} done={load} />;
  }
  if (reset !== null) {
    // A link also works on a device that is still signed in.
    return <Reset key={reset} link={reset} done={() => { go("home", true); load(); }} cancel={() => go("home", true)} />;
  }
  if (!session.user) return <SignIn done={load} forgot={() => go(FORGOT)} />;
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
  const [page, detail, more] = under.split("/");
  if (!known) return null;

  return (
    <Context.Provider value={{ user, names, nameOf, version, refresh }}>
      {page === "home" || page === "live" ? (
        <main className="page still"><Watch live={page === "live"} /></main>
      ) : (
        <main className="page" key={page}>
          {page === "visits" && <Visits />}
          {page === "species" && <Species open={detail ? decodeURIComponent(detail) : null} about={more === "about"} />}
          {page === "settings" && <Settings open={detail ?? null} />}
        </main>
      )}
      {visit !== null && <VisitPlayer key={visit} id={visit} close={close} />}
    </Context.Provider>
  );
}
