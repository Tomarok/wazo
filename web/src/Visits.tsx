import { useState } from "react";
import { clock, day, t } from "./i18n";
import { Top } from "./Top";
import { More, useVisits } from "./useVisits";
import { VisitRow } from "./VisitRow";

const FILTERS = { all: "", favorites: "&favorite=true", toIdentify: "&species=unknown" };
type Filter = keyof typeof FILTERS;

export function Visits() {
  const [filter, setFilter] = useState<Filter>("all");
  const { visits, more } = useVisits(FILTERS[filter]);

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
        {more && <More load={more} />}
      </div>
    </>
  );
}
