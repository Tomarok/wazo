const PATHS = {
  live: "M3 7h12v10H3zM15 11l6-3v8l-6-3",
  visits: "M4 5h16v14H4zM10 9l5 3-5 3z",
  species: "M4 14c0-5 4-9 9-9 3 0 5 2 5 5l3 1-3 2c0 4-3 6-7 6-4 0-7-2-7-5zM14 9h.01",
  settings: "M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4",
  sound: "M4 9v6h4l5 4V5L8 9zM17 9a4 4 0 0 1 0 6",
  muted: "M4 9v6h4l5 4V5L8 9zM17 10l4 4M21 10l-4 4",
  expand: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
  close: "M6 6l12 12M18 6L6 18",
  star: "M12 4l2.5 5.2 5.5.8-4 4 1 5.6-5-2.7-5 2.7 1-5.6-4-4 5.5-.8z",
  trash: "M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13",
};
export type IconName = keyof typeof PATHS;

export const Icon = ({ name, filled = false }: { name: IconName; filled?: boolean }) => (
  <svg className={filled ? "icon filled" : "icon"} viewBox="0 0 24 24" aria-hidden="true">
    <path d={PATHS[name]} />
  </svg>
);
