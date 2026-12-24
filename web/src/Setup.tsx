import { type FormEvent, useState } from "react";
import { ApiError, type RegionSummary, api } from "./api";
import { CameraForm } from "./CameraForm";
import { Gate, Password } from "./Gate";
import { t } from "./i18n";
import { RegionCard, RegionPicker } from "./RegionPicker";

const STEPS = ["account", "camera", "region"] as const;
type Step = (typeof STEPS)[number];

// The account exists after the first step: a reload must not skip the two others.
const SAVED = "wazo:setup";
export const setupPending = () => STEPS.includes(localStorage.getItem(SAVED) as Step);

/** First run: the account, then the camera and the region, which can both wait. */
export function Setup({ fresh, done }: { fresh: boolean; done: () => void }) {
  const [step, setStep] = useState<Step>(() => (!fresh && setupPending() ? (localStorage.getItem(SAVED) as Step) : "account"));
  const [region, setRegion] = useState<RegionSummary | null>(null);
  const position = STEPS.indexOf(step);
  const open = (next: Step) => {
    localStorage.setItem(SAVED, next);
    setStep(next);
  };
  const finish = () => {
    localStorage.removeItem(SAVED);
    done();
  };
  return (
    <Gate step={position + 1}>
      <p className="step">{t("step")} {position + 1} {t("of")} {STEPS.length}</p>
      {step === "account" && <Account next={() => open("camera")} taken={finish} />}
      {step === "camera" && (
        <>
          <h1>{t("setupCamera")}</h1>
          <CameraForm saved={() => open("region")} />
          <button className="quiet" onClick={() => open("region")}>{t("later")}</button>
        </>
      )}
      {step === "region" && (
        <>
          <h1>{t("setupRegion")}</h1>
          {region ? (
            <>
              <RegionCard region={region} />
              <button className="primary" onClick={finish}>{t("seeFeeder")}</button>
              <button className="quiet" onClick={() => setRegion(null)}>{t("otherTown")}</button>
            </>
          ) : (
            <>
              <p>{t("regionHelp")}</p>
              <RegionPicker chosen={setRegion} />
              <button className="quiet" onClick={finish}>{t("later")}</button>
            </>
          )}
        </>
      )}
    </Gate>
  );
}

function Account({ next, taken }: { next: () => void; taken: () => void }) {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("setup", "POST", { name, password });
      next();
    } catch (cause) {
      // Someone else created the first account meanwhile.
      if (cause instanceof ApiError && cause.status === 409) return taken();
      setError(t("failed"));
      setBusy(false);
    }
  }
  return (
    <>
      <h1>{t("welcome")}</h1>
      <p>{t("setupHelp")}</p>
      <form onSubmit={submit}>
        <label>
          {t("yourName")}
          <input required maxLength={40} autoComplete="username" spellCheck={false} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <Password label={t("password")} help={t("passwordHelp")} minLength={10} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{t("create")}</button>
      </form>
    </>
  );
}
