import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { type SpeciesRow, photo } from "./api";
import { useWazo } from "./App";
import { Framed } from "./Framed";
import { t } from "./i18n";
import { Icon } from "./Icon";
import { watchWidth, wideScreen } from "./navigation";
import { knownPortrait, loadPortrait, portraitPhoto } from "./preload";

const TOPICS = { looks: "looks", food: "food", habitat: "habitat", nest: "nest", song: "song" } as const;

/** Portrait of the species: a large photo takes the place of the visit's, with the text over it. */
export function About({ row, close }: { row: SpeciesRow; close: () => void }) {
  const { nameOf } = useWazo();
  const dialog = useRef<HTMLDialogElement>(null);
  const [portrait, setPortrait] = useState(() => knownPortrait(row.species));
  // Only a portrait that comes late has to melt over the photo of the visit.
  const [late] = useState(!portrait);
  const [failed, setFailed] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const wide = useSyncExternalStore(watchWidth, () => wideScreen.matches);

  useEffect(() => {
    dialog.current?.showModal();
    dialog.current?.focus();
  }, []);
  const load = () => {
    setFailed(false);
    loadPortrait(row.species).then(setPortrait, () => setFailed(true));
  };
  useEffect(load, [row.species]);

  // Part of the photo under the text.
  const covered = wide ? { right: 0.28 } : { bottom: 0.2 };
  return (
    <dialog
      ref={dialog}
      tabIndex={-1}
      className={leaving ? "about leaving" : "about"}
      onCancel={(event) => {
        event.preventDefault();
        setLeaving(true);
      }}
      onAnimationEnd={(event) => event.animationName === "leave" && close()}
      onClose={close}
      aria-label={nameOf(row.species)}
    >
      <div className="about-photo">
        {!portrait?.photo && row.photo_visit && <Framed light={photo(row.photo_visit, "light")} full={photo(row.photo_visit)} box={row.photo_box} covered={covered} />}
        {portrait?.photo && (
          <div className={late ? "portrait arriving" : "portrait"}>
            <Framed light={portraitPhoto(row.species, true)} full={portraitPhoto(row.species)} box={portrait.photo.box} covered={covered} />
          </div>
        )}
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
      <button className="square right" aria-label={t("close")} onClick={() => setLeaving(true)}><Icon name="close" /></button>
    </dialog>
  );
}
