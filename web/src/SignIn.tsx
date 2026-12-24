import { type FormEvent, useEffect, useState } from "react";
import { ApiError, api } from "./api";
import { Gate, Password } from "./Gate";
import { t } from "./i18n";

const status = (cause: unknown) => (cause instanceof ApiError ? cause.status : 0);

export function SignIn({ done, forgot }: { done: () => void; forgot: () => void }) {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("login", "POST", { name, password });
      done();
    } catch (cause) {
      setError(t(status(cause) === 401 ? "wrong" : status(cause) === 429 ? "throttled" : "failed"));
      setBusy(false);
    }
  }

  return (
    <Gate>
      <h1>{t("signInTitle")}</h1>
      <form onSubmit={submit}>
        <label>
          {t("name")}
          <input required maxLength={40} autoComplete="username" autoCapitalize="none" spellCheck={false} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <Password label={t("password")} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{t("signIn")}</button>
      </form>
      <button className="quiet" onClick={forgot}>{t("forgot")}</button>
    </Gate>
  );
}

/** New password with a single-use code, typed or received in a link. */
export function Reset({ link, done, cancel }: { link: string; done: () => void; cancel: () => void }) {
  const [code, setCode] = useState(link);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function send(body: { code: string; password?: string }) {
    setBusy(true);
    setError("");
    try {
      const account = await api<{ name: string }>("reset", "POST", body);
      if (body.password) return done();
      setName(account.name);
    } catch (cause) {
      if (status(cause) === 410) setName("");
      setError(t(status(cause) === 410 ? "badCode" : status(cause) === 429 ? "throttled" : "failed"));
    }
    setBusy(false);
  }
  useEffect(() => {
    if (link) send({ code: link });
  }, [link]);

  return (
    <Gate>
      {name ? (
        <>
          <h1>{t("hello")} {name}</h1>
          <p>{t("resetHelp")}</p>
          <form onSubmit={(e) => { e.preventDefault(); send({ code, password }); }}>
            <input hidden readOnly autoComplete="username" value={name} />
            <Password label={t("newPassword")} help={t("passwordHelp")} minLength={10} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            {error && <p role="alert">{error}</p>}
            <button className="primary" disabled={busy}>{t("saveAndSignIn")}</button>
          </form>
        </>
      ) : (
        <>
          <h1>{t("forgot")}</h1>
          <p>{t("codeHelp")}</p>
          <form onSubmit={(e) => { e.preventDefault(); send({ code }); }}>
            <label>
              {t("code")}
              <input required className="code" maxLength={20} placeholder="ABCD-2345" autoComplete="one-time-code" autoCapitalize="characters" spellCheck={false} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} />
            </label>
            {error && <p role="alert">{error}</p>}
            <button className="primary" disabled={busy}>{t("next")}</button>
          </form>
          <details>
            <summary>{t("iAmAdmin")}</summary>
            <p>{t("adminCodeHelp")}</p>
            <code>docker exec wazo wazo reset-password</code>
          </details>
        </>
      )}
      <button className="quiet" onClick={cancel}>{t("backToSignIn")}</button>
    </Gate>
  );
}
