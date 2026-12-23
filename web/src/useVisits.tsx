import { useEffect, useRef, useState } from "react";
import { type Visit, api } from "./api";
import { useWazo } from "./App";
import { t } from "./i18n";

const PAGE = 40;

/** Visits matching a filter, fetched page by page. `more` is null once all are there. */
export function useVisits(filter: string) {
  const { version } = useWazo();
  const [state, setState] = useState<{ filter: string; visits: Visit[]; complete: boolean } | null>(null);
  const busy = useRef(false);
  const shown = useRef(0);
  const current = state?.filter === filter ? state : null;
  shown.current = current?.visits.length ?? 0;

  useEffect(() => {
    let active = true;
    // After a correction, reload what was on screen so the list does not jump.
    const limit = Math.min(100, Math.max(PAGE, shown.current));
    api<Visit[]>(`visits?limit=${limit}${filter}`).then(
      (visits) => active && setState({ filter, visits, complete: visits.length < limit }),
      () => active && setState({ filter, visits: [], complete: true }),
    );
    return () => {
      active = false;
    };
  }, [filter, version]);

  async function more() {
    if (busy.current || !current) return;
    busy.current = true;
    try {
      const rows = await api<Visit[]>(`visits?limit=${PAGE}&before=${current.visits.at(-1)!.started_at}${filter}`);
      setState((now) => (now === current ? { filter, visits: [...current.visits, ...rows], complete: rows.length < PAGE } : now));
    } catch {
      // The button stays there for another try.
    } finally {
      busy.current = false;
    }
  }
  return { visits: current?.visits ?? null, more: current && !current.complete ? more : null };
}

/** Loads the next page as it comes near the screen. A tap works too. */
export function More({ load }: { load: () => void }) {
  const button = useRef<HTMLButtonElement>(null);
  const latest = useRef(load);
  latest.current = load;
  useEffect(() => {
    const observer = new IntersectionObserver(([entry]) => entry.isIntersecting && latest.current(), { rootMargin: "600px" });
    observer.observe(button.current!);
    return () => observer.disconnect();
  }, [load]);
  return <button ref={button} className="secondary" onClick={load}>{t("more")}</button>;
}
