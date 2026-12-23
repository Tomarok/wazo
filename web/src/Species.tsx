import { useEffect, useState } from "react";
import { type SpeciesRow, type Visit, api } from "./api";
import { useWazo } from "./App";
import { count, day, t } from "./i18n";
import { Icon } from "./Icon";
import { Photo } from "./Photo";
import { Top } from "./Top";
import { VisitRow } from "./VisitRow";

const WEEK = 7 * 86400;

export function Species() {
  const { nameOf, version } = useWazo();
  const [rows, setRows] = useState<SpeciesRow[] | null>(null);
  const [expected, setExpected] = useState<string[]>([]);
  const [open, setOpen] = useState<SpeciesRow | null>(null);

  useEffect(() => {
    api<SpeciesRow[]>("species").then(setRows, () => setRows([]));
    api<string[]>("species/expected").then(setExpected, () => null);
  }, [version]);

  if (!rows) return null;
  if (open) return <Page row={open} back={() => setOpen(null)} />;
  return (
    <>
      <Top title={t("species")} detail={rows.length ? `${count(rows.length, "speciesOne", "speciesMany")} ${t("album")}` : undefined} />
      <div className="content">
        {!rows.length && <div className="empty"><h2>{t("noSpecies")}</h2><p>{t("noSpeciesHelp")}</p></div>}
        <div className="album">
          {rows.map((row) => (
            <button key={row.species} onClick={() => setOpen(row)}>
              {row.photo_visit && <Photo visit={row.photo_visit} />}
              <strong>{nameOf(row.species)}</strong>
              <small>{Date.now() / 1000 - row.first_at < WEEK && `${t("newOne")}, `}{count(row.visits, "visitOne", "visitMany")}</small>
            </button>
          ))}
          {expected.map((species) => (
            <div key={species}>
              <span className="shadow"><img src="/silhouette.svg" alt="" /></span>
              <strong>{nameOf(species)}</strong>
              <small>{t("notYet")}</small>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}

function Page({ row, back }: { row: SpeciesRow; back: () => void }) {
  const { nameOf, version } = useWazo();
  const [visits, setVisits] = useState<Visit[]>([]);
  useEffect(() => {
    api<Visit[]>(`visits?limit=100&species=${encodeURIComponent(row.species)}`).then(setVisits, () => null);
  }, [row.species, version]);

  return (
    <div className="bird-page">
      <div className="hero">
        {row.photo_visit && <Photo visit={row.photo_visit} />}
        <button className="square left" aria-label={t("back")} onClick={back}><Icon name="back" /></button>
      </div>
      <div className="body">
        <p className="latin">{row.species}</p>
        <h1>{nameOf(row.species)}</h1>
        <p className="tags"><em>{count(row.visits, "visitOne", "visitMany")}</em></p>
        <dl>
          <dt>{t("first")}</dt><dd>{day(row.first_at)}</dd>
          <dt>{t("last")}</dt><dd>{day(row.last_at)}</dd>
        </dl>
        {visits.map((visit) => <VisitRow key={visit.id} visit={visit} />)}
      </div>
    </div>
  );
}
