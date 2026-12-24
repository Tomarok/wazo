import { useEffect, useRef, useState } from "react";
import { type Portrait, type SpeciesRow, api } from "./api";
import { useWazo } from "./App";
import { language, t } from "./i18n";
import { Icon } from "./Icon";
import { Photo } from "./Photo";

const TOPICS = { looks: "looks", food: "food", habitat: "habitat", nest: "nest", song: "song" } as const;

/** Portrait of the species: a large photo takes the place of the visit's, with the text over it. */
export function About({ row, close }: { row: SpeciesRow; close: () => void }) {
  const { nameOf } = useWazo();
  const dialog = useRef<HTMLDialogElement>(null);
  const [portrait, setPortrait] = useState<Portrait | null>(null);
  const [failed, setFailed] = useState(false);
  const [ready, setReady] = useState(false);
  const path = `species/${encodeURIComponent(row.species)}/about`;

  useEffect(() => {
    dialog.current?.showModal();
    dialog.current?.focus();
  }, []);
  const load = () => {
    setFailed(false);
    api<Portrait>(`${path}?language=${language}`).then(setPortrait, () => setFailed(true));
  };
  useEffect(load, [path]);

  return (
    <dialog ref={dialog} tabIndex={-1} className="about" onClose={close} aria-label={nameOf(row.species)}>
      <div className="about-photo">
        {row.photo_visit && <Photo visit={row.photo_visit} full />}
        {portrait?.photo && <img className={ready ? "large ready" : "large"} src={`/api/${path}/photo`} alt="" onLoad={() => setReady(true)} />}
      </div>
      <div className="about-scroll">
        <div className="about-text">
          <p className="latin">{row.species}</p>
          <h1>{nameOf(row.species)}</h1>
          {!portrait && !failed && <p className="wait" role="status">{t("loadingAbout")}</p>}
          {failed && (
            <>
              <p role="alert">{t("aboutFailed")}</p>
              <button className="secondary" onClick={load}>{t("retry")}</button>
            </>
          )}
          {portrait?.text && <p className="intro">{portrait.text}</p>}
          {portrait?.details.map(({ topic, text }) => (
            <section key={topic}>
              <h2>{t(TOPICS[topic])}</h2>
              <p>{text}</p>
            </section>
          ))}
          {portrait && (
            <p className="credits">
              {portrait.source && <a href={portrait.source} target="_blank" rel="noreferrer">{t("textFrom")}</a>}
              {portrait.photo && (
                <a href={portrait.photo.source} target="_blank" rel="noreferrer">
                  {t("photoBy")} {[portrait.photo.author, portrait.photo.site, portrait.photo.license].filter(Boolean).join(", ")}
                </a>
              )}
            </p>
          )}
        </div>
      </div>
      <button className="square right" aria-label={t("close")} onClick={() => dialog.current?.close()}><Icon name="close" /></button>
    </dialog>
  );
}
