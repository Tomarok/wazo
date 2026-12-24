import { type Portrait, api, photo } from "./api";
import { language } from "./i18n";

const path = (species: string) => `species/${encodeURIComponent(species)}/about`;
export const portraitPhoto = (species: string, light = false) => `/api/${path(species)}/photo?size=${light ? "light" : "full"}`;

// The images are kept: the browser would otherwise be free to drop them before they are shown.
const images = new Map<string, Promise<unknown>>();
const KEPT = 12;

/** Downloads and decodes a photo ahead of time. */
export function preload(url: string) {
  const known = images.get(url);
  if (known) return known;
  const image = new Image();
  image.src = url;
  const ready = image.decode().then(() => image, () => images.delete(url));
  images.set(url, ready);
  if (images.size > KEPT) images.delete(images.keys().next().value!);
  return ready;
}

/** The page of a species is about to open. */
export const preloadVisit = (visit: number | null) => {
  if (!visit) return;
  preload(photo(visit, "light"));
  preload(photo(visit, "full"));
};

const portraits = new Map<string, Portrait>();
const pending = new Map<string, Promise<Portrait>>();
export const knownPortrait = (species: string) => portraits.get(species) ?? null;

/** Text and photo of a species, asked as soon as its page opens to be ready for a tap on "i". */
export function loadPortrait(species: string) {
  const known = pending.get(species);
  if (known) return known;
  const request = api<Portrait>(`${path(species)}?language=${language}`).then(async (portrait) => {
    if (portrait.photo) {
      await preload(portraitPhoto(species, true));
      preload(portraitPhoto(species));
    }
    portraits.set(species, portrait);
    return portrait;
  });
  pending.set(species, request);
  request.catch(() => pending.delete(species));
  return request;
}
