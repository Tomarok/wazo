import { type InputHTMLAttributes, type ReactNode, useState } from "react";
import { t } from "./i18n";

type Props = { step?: number; children: ReactNode };

/**
 * Screens shown before the feeder: the bird of the logo sits on the edge of the sheet
 * and hops along it at each step of the first run.
 */
export const Gate = ({ step, children }: Props) => (
  <main className="gate">
    <div className="perch">
      <svg className="bird" data-step={step} viewBox="205 282 614 460" aria-hidden="true">
        <path fill="#d3673e" d="M512 399C532 381 552 357 570 330C590 300 623 282 660 282C702 282 738 305 757 343C779 345 801 355 819 370C765 376 730 410 730 462C728 581 631 677 512 677C484 677 457 672 432 662L440 500Z" />
        <path fill="#311b11" d="M340 610L205 742H371L468 614L440 590Z" />
        <path fill="#e2a535" d="M246 611L512 400C520 396 528 395 537 395C577 395 609 429 609 472C609 560 492 629 360 629C320 629 281 623 246 611Z" />
      </svg>
    </div>
    <div className="gate-sheet"><div>{children}</div></div>
  </main>
);

type PasswordProps = { label: string; help?: string } & InputHTMLAttributes<HTMLInputElement>;

export function Password({ label, help, ...input }: PasswordProps) {
  const [shown, setShown] = useState(false);
  return (
    <label>
      {label}
      <span className="secret">
        <input required autoCapitalize="none" spellCheck={false} {...input} type={shown ? "text" : "password"} />
        <button type="button" aria-pressed={shown} onClick={() => setShown(!shown)}>{t(shown ? "hide" : "show")}</button>
      </span>
      {help && <small>{help}</small>}
    </label>
  );
}
