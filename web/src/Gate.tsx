import { type InputHTMLAttributes, type ReactNode, useEffect, useState } from "react";
import { BIRDS } from "./birds";
import { t } from "./i18n";

type Props = { step?: number; children: ReactNode };

// Another bird at each opening, then another one at each step.
const first = Math.floor(Math.random() * BIRDS.length);
const birdAt = (step: number) => BIRDS[(first + step) % BIRDS.length];

/** Screens shown before the feeder: a bird, and the sheet over it or beside it. */
export function Gate({ step = 0, children }: Props) {
  const bird = birdAt(step);
  useEffect(() => {
    if (step) new Image().src = `/birds/${birdAt(step + 1).file}.webp`;
  }, [step]);
  return (
    <main className="gate">
      <div className="view">
        {/* The previous bird stays below while the next one appears. */}
        {step > 1 && <img key={birdAt(step - 1).file} src={`/birds/${birdAt(step - 1).file}.webp`} alt="" style={{ objectPosition: birdAt(step - 1).focus }} />}
        <img key={bird.file} src={`/birds/${bird.file}.webp`} alt="" style={{ objectPosition: bird.focus }} />
      </div>
      <div className="gate-sheet"><div>{children}</div></div>
    </main>
  );
}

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
