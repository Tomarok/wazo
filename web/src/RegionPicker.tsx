import { useEffect, useState } from "react";
import { ApiError, type RegionSummary, api } from "./api";
import { language, t } from "./i18n";
import { Icon } from "./Icon";

type Town = { name: string; detail: string; latitude: number; longitude: number };

/** The chosen town, with birds of the area as a proof that it is the right place. */
export const RegionCard = ({ region }: { region: RegionSummary }) => (
  <section className="place">
    <Icon name="pin" />
    <div>
      <h2>{region.name}</h2>
      <p>{region.species} {t("speciesAround")}{region.area && region.area !== region.name && `, ${t("area")} ${region.area}`}</p>
      {region.common.length > 0 && (
        <>
          <h3>{t("mostSeen")}</h3>
          <ul>{region.common.map((names) => <li key={names.en ?? names.fr}>{names[language] ?? names.en}</li>)}</ul>
        </>
      )}
    </div>
  </section>
);

/** Towns appear while typing. Choosing one loads its birds, which takes about ten seconds. */
export function RegionPicker({ chosen }: { chosen: (region: RegionSummary) => void }) {
  const [query, setQuery] = useState("");
  const [towns, setTowns] = useState<Town[] | null>(null);
  const [loading, setLoading] = useState<Town | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const text = query.trim();
    setTowns(null);
    setError("");
    if (text.length < 2) return;
    let current = true;
    const wait = setTimeout(() => {
      api<Town[]>(`towns?language=${language}&q=${encodeURIComponent(text)}`).then(
        (found) => current && setTowns(found),
        () => current && setError(t("failed")),
      );
    }, 250);
    return () => {
      current = false;
      clearTimeout(wait);
    };
  }, [query]);

  async function choose(town: Town) {
    setLoading(town);
    setError("");
    try {
      const { name, latitude, longitude } = town;
      chosen(await api<RegionSummary>("region", "PUT", { name, latitude, longitude }));
    } catch (cause) {
      setError(t(cause instanceof ApiError && cause.status === 422 ? "regionPoor" : "failed"));
    }
    setLoading(null);
  }

  if (loading) return <p className="searching" role="status">{t("loadingBirds")} {loading.name}…</p>;
  return (
    <div className="picker">
      <label>
        {t("town")}
        <input type="search" autoComplete="off" spellCheck={false} placeholder={t("townExample")} value={query} onChange={(e) => setQuery(e.target.value)} />
      </label>
      {error && <p role="alert">{error}</p>}
      {towns?.length === 0 && <p>{t("noTown")}</p>}
      {!!towns?.length && (
        <ul className="towns">
          {towns.map((town) => (
            <li key={`${town.latitude},${town.longitude}`}>
              <button type="button" onClick={() => choose(town)}><strong>{town.name}</strong><small>{town.detail}</small></button>
            </li>
          ))}
        </ul>
      )}
      <small className="sources">{t("sources")}</small>
    </div>
  );
}
