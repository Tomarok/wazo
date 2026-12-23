import { photo } from "./api";

const EMPTY = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";

/** Photo of a visit, light unless `full`, loaded only when it comes near the screen. A missing file leaves a plain tile instead of a broken icon. */
export const Photo = ({ visit, full = false }: { visit: number; full?: boolean }) => (
  <img
    src={photo(visit, !full)}
    alt=""
    loading="lazy"
    decoding="async"
    onError={(event) => {
      if (event.currentTarget.src !== EMPTY) event.currentTarget.src = EMPTY;
    }}
  />
);
