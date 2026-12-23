import { useEffect, useState } from "react";
import { type SpeciesRow, api } from "./api";
import { useWazo } from "./App";
import { clock, count, day, t } from "./i18n";
import { Icon } from "./Icon";
import { Photo } from "./Photo";
import { Top } from "./Top";
import { More, useVisits } from "./useVisits";
import { VisitTile } from "./VisitGroup";

const NEW_FOR = 48 * 3600;

export function Species() {
  const { nameOf, version } = useWazo();
  const [rows, setRows] = useState<SpeciesRow[] | null>(null);
  const [expected, setExpected] = useState<string[]>([]);
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    api<SpeciesRow[]>("species").then(setRows, () => setRows([]));
    api<string[]>("species/expected").then(setExpected, () => null);
  }, [version]);

  if (!rows) return null;
  // Read again after a correction: the count changes, and the species may be gone.
  const row = rows.find((item) => item.species === open);
  if (row) return <Page row={row} back={() => setOpen(null)} />;
  return (
    <>
      <Top title={t("species")} detail={rows.length ? count(rows.length, "speciesOne", "speciesMany") : undefined} />
      <div className="content">
        {!rows.length && <div className="empty"><h2>{t("noSpecies")}</h2><p>{t("noSpeciesHelp")}</p></div>}
        <div className="album">
          {rows.map((row) => (
            <button key={row.species} onClick={() => setOpen(row.species)}>
              {row.photo_visit && <Photo visit={row.photo_visit} />}
              <strong>
                {nameOf(row.species)}
                {Date.now() / 1000 - row.first_at < NEW_FOR && <span className="new" role="img" aria-label={t("newOne")} />}
              </strong>
              <small>{count(row.visits, "visitOne", "visitMany")}</small>
            </button>
          ))}
          {expected.map((species) => (
            <div key={species}>
              <span className="shadow"><img src="/silhouette.svg" alt="" loading="lazy" /></span>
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
  const { nameOf } = useWazo();
  const { visits, more } = useVisits(`&species=${encodeURIComponent(row.species)}`);
  return (
    <div className="bird-page">
      <div className="hero">
        {row.photo_visit && <Photo visit={row.photo_visit} full />}
        <button className="square left" aria-label={t("back")} onClick={back}><Icon name="back" /></button>
      </div>
      <div className="body">
        <p className="latin">{row.species}</p>
        <h1>{nameOf(row.species)}</h1>
        <p className="tags"><em>{count(row.visits, "visitOne", "visitMany")}</em></p>
        <dl>
          <dt>{t("last")}</dt><dd>{day(row.last_at)}, {clock(row.last_at)}</dd>
        </dl>
        {Object.entries(Object.groupBy(visits ?? [], (visit) => day(visit.started_at))).map(([title, rows]) => (
          <section key={title}>
            <h2>{title}</h2>
            <div className="tiles">{rows!.map((visit) => <VisitTile key={visit.id} visit={visit} />)}</div>
          </section>
        ))}
        {more && <More load={more} />}
      </div>
    </div>
  );
}
