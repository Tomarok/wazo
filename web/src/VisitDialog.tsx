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

  useEffect(() => {
    dialog.current?.showModal();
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
    <dialog ref={dialog} onClose={close} aria-label={visit ? nameOf(visit.species) : t("visits")}>
      <button className="round" aria-label={t("close")} onClick={() => dialog.current?.close()}><Icon name="close" /></button>
      {visit && (
        <>
          <video src={`/api/visits/${id}/clip`} poster={photo(id)} controls playsInline />
          <div className="visit-body">
            <header>
              <div>
                <h1>{nameOf(visit.species)}</h1>
                <p>
                  {day(visit.started_at)}, {clock(visit.started_at)}
                  {visit.corrected ? `. ${t("corrected")}` : visit.species && visit.score ? `, ${t("sure")} ${Math.round(visit.score * 100)} %` : ""}
                </p>
              </div>
              <button className="round star" aria-pressed={visit.favorite} aria-label={t(visit.favorite ? "unfavorite" : "favorite")} onClick={() => update({ favorite: !visit.favorite })}>
                <Icon name="star" filled={visit.favorite} />
              </button>
            </header>
            <h2>{t("whichBird")}</h2>
            <input type="search" aria-label={t("searchBird")} placeholder={t("searchBird")} value={query} onChange={(e) => setQuery(e.target.value)} />
            <div className="choices">
              {choices.map((key) => (
                <button key={key} aria-pressed={visit.species === key} onClick={() => update({ species: key })}>{nameOf(key)}</button>
              ))}
              {!query && <button aria-pressed={visit.species === null} onClick={() => update({ species: null })}>{t("unknown")}</button>}
            </div>
            {user.role === "admin" && <button className="danger" onClick={remove}><Icon name="trash" />{t("remove")}</button>}
          </div>
        </>
      )}
      {error && <p role="alert" className="visit-body">{t("failed")}</p>}
    </dialog>
  );
}
