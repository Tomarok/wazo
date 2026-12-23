import { photo } from "./api";

/** Photo of a visit. A missing file leaves a plain tile instead of a broken icon. */
export const Photo = ({ visit }: { visit: number }) => (
  <img src={photo(visit)} alt="" loading="lazy" onError={(e) => e.currentTarget.removeAttribute("src")} />
);
