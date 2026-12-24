import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { type Rarity, type SpeciesRow, api, photo } from "./api";
import { About } from "./About";
import { useWazo } from "./App";
import { Framed } from "./Framed";
import { clock, count, day, t } from "./i18n";
import { Icon } from "./Icon";
import { go } from "./navigation";
import { Photo } from "./Photo";
import { loadPortrait, preloadVisit } from "./preload";
import { Top } from "./Top";
import { More, useVisits } from "./useVisits";
import { VisitTile } from "./VisitGroup";

const Level = ({ rarity }: { rarity: Rarity | null }) => rarity && <em className={`level ${rarity}`}>{t(rarity)}</em>;

export function Species({ open, about }: { open: string | null; about: boolean }) {
  const { user, nameOf, version } = useWazo();
  const [rows, setRows] = useState<SpeciesRow[] | null>(null);

  useEffect(() => {
    api<SpeciesRow[]>("species").then(setRows, () => setRows([]));
  }, [version]);

  // Opening a species removes its red dot, for this user on every device.
  const unseen = rows?.some((item) => item.species === open && item.new);
  useEffect(() => {
    if (!open || !unseen) return;
    api(`species/${encodeURIComponent(open)}/seen`, "PUT").then(
      () => setRows((all) => all && all.map((item) => (item.species === open ? { ...item, new: false } : item))),
      () => {},
    );
  }, [open, unseen]);

  if (!rows) return null;
  // Read again after a correction: the count changes, and the species may be gone.
  const row = rows.find((item) => item.species === open);
  if (row) {
    const page = `species/${encodeURIComponent(row.species)}`;
    return (
      <>
        <Page row={row} />
        {about && <About row={row} close={() => go(page, true)} />}
      </>
    );
  }
  return (
    <>
      <Top title={t("species")} detail={rows.length ? count(rows.length, "speciesOne", "speciesMany") : undefined} />
      <div className="content">
        {!rows.length && <div className="empty"><h2>{t("noSpecies")}</h2><p>{t("noSpeciesHelp")}</p></div>}
        {user.role === "admin" && rows.length > 0 && !rows[0].rarity && <a className="hint" href="#settings/region">{t("rarityHelp")}<Icon name="info" /></a>}
        <div className="album">
          {rows.map((row) => (
            <button key={row.species} onPointerDown={() => preloadVisit(row.photo_visit)} onClick={() => go(`species/${encodeURIComponent(row.species)}`)}>
              {row.photo_visit && <Photo visit={row.photo_visit} />}
              {row.new && <span className="new" role="img" aria-label={t("newOne")} />}
              <Level rarity={row.rarity} />
              <strong>{nameOf(row.species)}</strong>
              <small>{count(row.visits, "visitOne", "visitMany")}</small>
            </button>
          ))}
        </div>
      </div>
    </>
  );
}

function Page({ row }: { row: SpeciesRow }) {
  const { nameOf } = useWazo();
  const { visits, more } = useVisits(`&species=${encodeURIComponent(row.species)}`);
  const body = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const summary = useRef<HTMLDivElement>(null);
  // Ready before the tap on "i". A failure is shown there, with a way to try again.
  useEffect(() => {
    loadPortrait(row.species).catch(() => null);
  }, [row.species]);
  // The visible part of the sheet is as tall as its text: a long name takes two lines.
  useLayoutEffect(() => {
    const page = body.current!.closest<HTMLElement>(".page")!;
    page.scrollTop = 0; // The album may have been scrolled.
    const measure = () => body.current?.parentElement?.style.setProperty("--summary", `${summary.current!.offsetHeight}px`);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(summary.current!);
    return () => observer.disconnect();
  }, []);
  // The page may also be scrolled by hand: the arrow follows.
  useEffect(() => {
    const page = body.current!.closest(".page")!;
    const follow = () => setOpen(page.scrollTop > 60);
    page.addEventListener("scroll", follow, { passive: true });
    return () => page.removeEventListener("scroll", follow);
  }, []);
  const toggle = () => {
    const page = body.current!.closest(".page")!;
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    page.scrollTo({ top: open ? 0 : body.current!.offsetTop, behavior: calm ? "auto" : "smooth" });
  };
  return (
    <div className="bird-page">
      <div className="hero">
        {row.photo_visit && <Framed light={photo(row.photo_visit, "light")} full={photo(row.photo_visit)} box={row.photo_box} />}
        <a className="square left" aria-label={t("back")} href="#species"><Icon name="back" /></a>
        <a className="square right info" aria-label={t("about")} href={`#species/${encodeURIComponent(row.species)}/about`}><span aria-hidden="true">{t("information")}</span><Icon name="about" /></a>
      </div>
      <div className="body" ref={body}>
        <header className="peek" onClick={toggle}>
          <div ref={summary}>
            <p className="latin">{row.species}</p>
            <h1>{nameOf(row.species)}</h1>
            <p className="tags"><em>{count(row.visits, "visitOne", "visitMany")}</em><Level rarity={row.rarity} /></p>
          </div>
          <button aria-expanded={open} aria-label={t("details")}><Icon name="up" /></button>
        </header>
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
