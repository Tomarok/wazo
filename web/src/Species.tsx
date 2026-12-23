import { useEffect, useState } from "react";
import { type SpeciesRow, type Visit, api } from "./api";
import { useWazo } from "./App";
import { count, day, moment, t } from "./i18n";
import { Icon } from "./Icon";
import { Photo } from "./Photo";
import { plumage } from "./plumage";

const WEEK = 7 * 86400;

export function Species() {
  const { nameOf, version } = useWazo();
  const [rows, setRows] = useState<SpeciesRow[] | null>(null);
  const [open, setOpen] = useState<SpeciesRow | null>(null);

  useEffect(() => {
    api<SpeciesRow[]>("species").then(setRows, () => setRows([]));
  }, [version]);

  if (!rows) return null;
  if (open) return <Page row={open} back={() => setOpen(null)} />;
  return (
    <div className="content">
      <h1>{rows.length ? `${count(rows.length, "speciesOne", "speciesMany")} ${t("album")}` : t("noSpecies")}</h1>
      {!rows.length && <p>{t("noSpeciesHelp")}</p>}
      <div className="album">
        {rows.map((row) => {
          const [background, color] = plumage(row.species);
          return (
            <button key={row.species} style={{ background, color }} onClick={() => setOpen(row)}>
              {row.photo_visit && <Photo visit={row.photo_visit} />}
              <span>
                <strong>{nameOf(row.species)}</strong>
                <small>
                  {Date.now() / 1000 - row.first_at < WEEK && `${t("newOne")}, `}
                  {count(row.visits, "visitOne", "visitMany")}
                </small>
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function Page({ row, back }: { row: SpeciesRow; back: () => void }) {
  const { nameOf } = useWazo();
  const [visits, setVisits] = useState<Visit[]>([]);
  const [background, color] = plumage(row.species);
  useEffect(() => {
    api<Visit[]>(`visits?limit=100&species=${encodeURIComponent(row.species)}`).then(setVisits, () => null);
  }, [row.species]);

  return (
    <div className="content">
      <header className="species-head" style={{ background, color }}>
        {row.photo_visit && <Photo visit={row.photo_visit} />}
        <div>
          <h1>{nameOf(row.species)}</h1>
          <p><i>{row.species}</i></p>
          <p>{count(row.visits, "visitOne", "visitMany")}</p>
          <p>{t("first")} : {day(row.first_at)}</p>
          <p>{t("last")} : {day(row.last_at)}</p>
        </div>
        <button className="round" aria-label={t("close")} onClick={back}><Icon name="close" /></button>
      </header>
      <div className="visits">
        {visits.map((visit) => (
          <a key={visit.id} href={`#visit/${visit.id}`}>
            <Photo visit={visit.id} />
            <time>{moment(visit.started_at)}</time>
          </a>
        ))}
      </div>
    </div>
  );
}
