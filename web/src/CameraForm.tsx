import { useState } from "react";
import { api } from "./api";
import { Password } from "./Gate";
import { t } from "./i18n";

type Probe = { ok: boolean; width?: number; height?: number; audio?: boolean; error?: string };

const reason = (error = "") =>
  /401|unauthori[sz]ed|403|forbidden/i.test(error) ? t("cameraDenied")
  : /timeout|timed out|no route|refused|unreachable|resolve|not known/i.test(error) ? t("cameraSilent")
  : `${t("cameraKo")} (${error})`;

/** Tests the camera, then saves it. Tapo cameras only need their address and account. */
export function CameraForm({ saved }: { saved: () => void }) {
  const [tapo, setTapo] = useState(true);
  const [host, setHost] = useState("");
  const [user, setUser] = useState("");
  const [password, setPassword] = useState("");
  const [full, setFull] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  // Special characters of the password would otherwise break the address.
  const url = tapo ? `rtsp://${encodeURIComponent(user)}:${encodeURIComponent(password)}@${host.trim()}/stream1` : full.trim();

  async function connect(test: boolean) {
    setBusy(true);
    setError("");
    setDone("");
    try {
      const probe = test ? await api<Probe>("camera/test", "POST", { url }) : null;
      if (probe && !probe.ok) {
        setError(reason(probe.error));
      } else {
        await api("camera", "PUT", { url });
        if (probe) setDone(`${t("cameraOk")} : ${probe.width} × ${probe.height}, ${t(probe.audio ? "withSound" : "noSound")}`);
        saved();
      }
    } catch {
      setError(t("failed"));
    }
    setBusy(false);
  }
  const change = (set: (value: string) => void) => (event: { target: { value: string } }) => {
    set(event.target.value);
    setError("");
  };
  const brand = (value: boolean) => () => {
    setTapo(value);
    setError("");
  };
  return (
    <>
      <div className="segments" role="group" aria-label={t("brand")}>
        <button type="button" aria-pressed={tapo} onClick={brand(true)}>Tapo</button>
        <button type="button" aria-pressed={!tapo} onClick={brand(false)}>{t("otherBrand")}</button>
      </div>
      <form onSubmit={(e) => { e.preventDefault(); connect(true); }}>
        {tapo ? (
          <>
            <label>
              {t("cameraHost")}
              <input required pattern="[A-Za-z0-9.:\-]+" placeholder="192.168.1.20" inputMode="url" autoCapitalize="none" autoComplete="off" spellCheck={false} value={host} onChange={change(setHost)} />
            </label>
            <label>
              {t("cameraUser")}
              <input required autoCapitalize="none" autoComplete="off" spellCheck={false} value={user} onChange={change(setUser)} />
            </label>
            <Password label={t("cameraPassword")} help={t("tapoHelp")} autoComplete="off" value={password} onChange={change(setPassword)} />
          </>
        ) : (
          <label>
            {t("cameraUrl")}
            <input required type="url" pattern="rtsps?://.+" placeholder="rtsp://" autoCapitalize="none" autoComplete="off" spellCheck={false} value={full} onChange={change(setFull)} />
            <small>{t("cameraHelp")}</small>
          </label>
        )}
        {error && <p role="alert">{error}</p>}
        <p role="status">{done}</p>
        <button className="primary" disabled={busy}>{t(busy ? "testing" : "connectCamera")}</button>
        {error && <button type="button" className="secondary" disabled={busy} onClick={() => connect(false)}>{t("saveAnyway")}</button>}
      </form>
    </>
  );
}
