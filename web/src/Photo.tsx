import { photo } from "./api";

const EMPTY = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";

/** Photo of a visit. A missing file leaves a plain tile instead of a broken icon. */
export const Photo = ({ visit }: { visit: number }) => (
  <img
    src={photo(visit)}
    alt=""
    loading="lazy"
    onError={(event) => {
      if (event.currentTarget.src !== EMPTY) event.currentTarget.src = EMPTY;
    }}
  />
);
