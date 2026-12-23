import type { Visit } from "./api";
import { useWazo } from "./App";
import { clock, count, moment, t } from "./i18n";
import { Icon } from "./Icon";
import { Photo } from "./Photo";

const sure = (visit: Visit) => (visit.species && visit.score && !visit.corrected ? `${Math.round(visit.score * 100)} %` : "");

/** Photo of a visit with its time, for lists where the bird is already named. */
export const VisitTile = ({ visit }: { visit: Visit }) => (
  <a className="tile" href={`#visit/${visit.id}`}>
    <Photo visit={visit.id} />
    <span className="caption"><time>{clock(visit.started_at)}</time>{sure(visit)}</span>
    {visit.favorite && <Icon name="heart" filled />}
  </a>
);

const hour = (visit: Visit) => new Date(visit.started_at * 1000).setMinutes(0, 0, 0);

/** Puts together the visits of one bird in a row, within the same hour. Newest first. */
export function groupVisits(visits: Visit[]) {
  const groups: Visit[][] = [];
  for (const visit of visits) {
    const last = groups.at(-1);
    if (last && last[0].species === visit.species && hour(last[0]) === hour(visit)) last.push(visit);
    else groups.push([visit]);
  }
  return groups;
}

export function VisitGroup({ visits, latest = false }: { visits: Visit[]; latest?: boolean }) {
  const { nameOf } = useWazo();
  const [newest, ...others] = visits;
  return (
    <div className={latest ? "group latest" : "group"}>
      <a className="group-head" href={`#visit/${newest.id}`}>
        <Photo visit={newest.id} />
        <span>
          <strong>{nameOf(newest.species)}</strong>
          <small>
            {others.length
              ? `${count(visits.length, "visitOne", "visitMany")}, ${clock(others.at(-1)!.started_at)} ${t("to")} ${clock(newest.started_at)}`
              : [moment(newest.started_at), sure(newest)].filter(Boolean).join(", ")}
          </small>
        </span>
        {newest.favorite && <Icon name="heart" filled />}
      </a>
      {others.length > 0 && <div className="strip">{others.map((visit) => <VisitTile key={visit.id} visit={visit} />)}</div>}
    </div>
  );
}
