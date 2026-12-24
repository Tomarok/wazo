import { photo } from "./api";

const EMPTY = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";

/** Square photo of a visit around its bird, loaded only when it comes near the screen. A missing file leaves a plain tile instead of a broken icon. */
export const Photo = ({ visit }: { visit: number }) => (
  <img
    src={photo(visit, "square")}
    alt=""
    loading="lazy"
    decoding="async"
    onError={(event) => {
      if (event.currentTarget.src !== EMPTY) event.currentTarget.src = EMPTY;
    }}
  />
);
