import type { Visit } from "./api";
import { useWazo } from "./App";
import { moment } from "./i18n";
import { Icon } from "./Icon";
import { Photo } from "./Photo";

export function VisitRow({ visit, latest = false, when = moment }: { visit: Visit; latest?: boolean; when?: (at: number) => string }) {
  const { nameOf } = useWazo();
  return (
    <a className={latest ? "visit latest" : "visit"} href={`#visit/${visit.id}`}>
      <Photo visit={visit.id} />
      <span>
        {visit.species && <i>{visit.species}</i>}
        <strong>{nameOf(visit.species)}</strong>
        <span className="tags">
          {visit.species && !visit.corrected && visit.score && <em>{Math.round(visit.score * 100)} %</em>}
          <em><time>{when(visit.started_at)}</time></em>
        </span>
      </span>
      {visit.favorite && <Icon name="heart" filled />}
      <Icon name="info" />
    </a>
  );
}
