import { useEffect, useMemo, useRef, useState } from "react";
import { type Visit, api, photo } from "./api";
import { useWazo } from "./App";
import { clock, day, t } from "./i18n";
import { Icon } from "./Icon";

const plain = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

export function VisitDialog({ id, close }: { id: number; close: () => void }) {
  const { user, names, nameOf, refresh } = useWazo();
  const dialog = useRef<HTMLDialogElement>(null);
  const [visit, setVisit] = useState<Visit | null>(null);
  const [query, setQuery] = useState("");
  const [error, setError] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const play = () => {
    setPlaying(true);
    video.current?.play().catch(() => null);
  };

  useEffect(() => {
    dialog.current?.showModal();
    dialog.current?.focus();
    api<Visit>(`visits/${id}`).then(setVisit, () => setError(true));
  }, [id]);

  const matches = useMemo(() => {
    const text = plain(query.trim());
    if (text.length < 2) return [];
    return Object.keys(names)
      .filter((key) => plain(`${nameOf(key)} ${key}`).includes(text))
      .slice(0, 8);
  }, [query, names, nameOf]);

  const update = (change: Partial<Pick<Visit, "species" | "favorite">>) =>
    api<Visit>(`visits/${id}`, "PATCH", change).then(
      (saved) => {
        setVisit(saved);
        setQuery("");
        setError(false);
        refresh();
      },
      () => setError(true),
    );
  async function remove() {
    if (!confirm(t("removeSure"))) return;
    try {
      await api(`visits/${id}`, "DELETE");
      refresh();
      close();
    } catch {
      setError(true);
    }
  }

  const choices = query.trim().length > 1 ? matches : (visit?.suggestions ?? []).map(([key]) => key);
  return (
    <dialog ref={dialog} tabIndex={-1} onClose={close} aria-label={visit ? nameOf(visit.species) : t("visits")}>
      <div className="bird-page">
        <div className={playing ? "hero playing" : "hero"}>
          {visit && <video ref={video} src={`/api/visits/${id}/clip`} poster={photo(id)} preload="none" controls={playing} playsInline />}
          <button className="square left" aria-label={t("close")} onClick={() => dialog.current?.close()}><Icon name="back" /></button>
          {visit && (
            <button className="square right" aria-pressed={visit.favorite} aria-label={t(visit.favorite ? "unfavorite" : "favorite")} onClick={() => update({ favorite: !visit.favorite })}>
              <Icon name="heart" filled={visit.favorite} />
            </button>
          )}
        </div>
        <div className="body">
          {visit && (
            <>
              {visit.species && <p className="latin">{visit.species}</p>}
              <h1>{nameOf(visit.species)}</h1>
              <p className="tags">
                {visit.corrected ? <em>{t("corrected")}</em> : visit.species && visit.score && <em>{Math.round(visit.score * 100)} %</em>}
                <em>{day(visit.started_at)}, {clock(visit.started_at)}</em>
              </p>
              {!playing && <button className="primary" onClick={play}><Icon name="play" filled />{t("play")}</button>}
              <h2>{t("whichBird")}</h2>
              <input type="search" aria-label={t("searchBird")} placeholder={t("searchBird")} value={query} onChange={(e) => setQuery(e.target.value)} />
              <div className="choices">
                {choices.map((key) => (
                  <button key={key} aria-pressed={visit.species === key} onClick={() => update({ species: key })}>{nameOf(key)}</button>
                ))}
                {!query && <button aria-pressed={visit.species === null} onClick={() => update({ species: null })}>{t("unknown")}</button>}
              </div>
              {user.role === "admin" && <button className="danger" onClick={remove}><Icon name="trash" />{t("remove")}</button>}
            </>
          )}
          {error && <p role="alert">{t("failed")}</p>}
        </div>
      </div>
    </dialog>
  );
}
