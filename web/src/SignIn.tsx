import { type FormEvent, useState } from "react";
import { ApiError, api } from "./api";
import { t } from "./i18n";

export function SignIn({ setup, done }: { setup: boolean; done: () => void }) {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(setup ? "setup" : "login", "POST", { name, password });
      done();
    } catch (cause) {
      const status = cause instanceof ApiError ? cause.status : 0;
      setError(status === 401 ? t("wrong") : status === 429 ? t("throttled") : t("failed"));
      setBusy(false);
    }
  }

  return (
    <main className="gate">
      <img src="/icon.svg" alt="" width="88" height="88" />
      <h1>{setup ? t("welcome") : "Wazo"}</h1>
      {setup && <p>{t("setupHelp")}</p>}
      <form onSubmit={submit}>
        <label>
          {t("name")}
          <input required maxLength={40} autoComplete="username" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          {t("password")}
          <input required type="password" minLength={setup ? 10 : undefined} autoComplete={setup ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} />
          {setup && <small>{t("passwordHelp")}</small>}
        </label>
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{setup ? t("create") : t("signIn")}</button>
      </form>
    </main>
  );
}
