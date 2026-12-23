import { clock, startOfDay, t } from "./i18n";

const SLOT = 1800;
const WIDTH = 7.5;

/** Visits of the day per half hour, drawn like a sound wave. The red line is now. */
export function Timeline({ starts }: { starts: number[] }) {
  const now = Date.now() / 1000;
  const slot = (at: number) => Math.floor((at - startOfDay()) / SLOT);
  // From 7 am to 8 pm at least, wider if a bird came earlier or if it is later.
  const from = Math.min(14, starts.length ? slot(starts[0]) : 14, slot(now));
  const to = Math.max(40, slot(now) + 1);
  const counts = Array.from({ length: to - from }, () => 0);
  for (const at of starts) counts[slot(at) - from]++;
  const peak = Math.max(...counts, 1);
  const width = counts.length * WIDTH;
  const line = ((now - startOfDay()) / SLOT - from) * WIDTH;
  const hour = (index: number) => clock(startOfDay() + index * SLOT);
  return (
    <div className="timeline">
      <p><span>{t("dayVisits")}</span><time>{clock(now)}</time></p>
      <svg viewBox={`0 0 ${width} 50`} preserveAspectRatio="none" aria-hidden="true">
        <path className="ahead" d={`M${line} 25H${width}`} />
        {counts.map((n, i) => {
          const height = n ? 8 + (n / peak) * 40 : 3;
          return (i + from) * SLOT <= now - startOfDay() && <rect key={i} x={i * WIDTH + 2} y={25 - height / 2} width="3" height={height} rx="1.5" />;
        })}
        <path className="now" d={`M${line} 0V50`} />
      </svg>
      <p className="hours"><span>{hour(from)}</span><span>{hour(to)}</span></p>
    </div>
  );
}
