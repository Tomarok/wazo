import { useEffect, useState } from "react";
import { type Visit, api } from "./api";
import { useWazo } from "./App";
import { clock, day, t } from "./i18n";
import { Top } from "./Top";
import { VisitRow } from "./VisitRow";

const PAGE = 40;
const FILTERS = { all: "", favorites: "&favorite=true", toIdentify: "&species=unknown" };
type Filter = keyof typeof FILTERS;

export function Visits() {
  const { version } = useWazo();
  const [filter, setFilter] = useState<Filter>("all");
  const [visits, setVisits] = useState<Visit[] | null>(null);
  const [complete, setComplete] = useState(false);

  useEffect(() => {
    let current = true;
    api<Visit[]>(`visits?limit=${PAGE}${FILTERS[filter]}`).then(
      (rows) => {
        if (!current) return;
        setVisits(rows);
        setComplete(rows.length < PAGE);
      },
      () => current && setVisits([]),
    );
    return () => {
      current = false;
    };
  }, [filter, version]);

  async function more() {
    const before = visits!.at(-1)!.started_at;
    const rows = await api<Visit[]>(`visits?limit=${PAGE}&before=${before}${FILTERS[filter]}`);
    setVisits([...visits!, ...rows]);
    setComplete(rows.length < PAGE);
  }

  const days = Object.entries(Object.groupBy(visits ?? [], (visit) => day(visit.started_at)));
  return (
    <>
      <Top title={t("visits")}>
        <div className="filters">
          {(Object.keys(FILTERS) as Filter[]).map((name) => (
            <button key={name} aria-pressed={filter === name} onClick={() => setFilter(name)}>{t(name)}</button>
          ))}
        </div>
      </Top>
      <div className="content">
        {visits?.length === 0 && <div className="empty"><h2>{t("noVisits")}</h2><p>{t("noVisitsHelp")}</p></div>}
        {days.map(([title, rows]) => (
          <section key={title}>
            <h2>{title}</h2>
            <div className="rows">{rows!.map((visit) => <VisitRow key={visit.id} visit={visit} when={clock} />)}</div>
          </section>
        ))}
        {visits && visits.length > 0 && !complete && <button className="secondary" onClick={more}>{t("more")}</button>}
      </div>
    </>
  );
}
