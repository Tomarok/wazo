import { useEffect, useRef, useState } from "react";
import { type Status, type Visit, api } from "./api";
import { useWazo } from "./App";
import { count, moment, startOfDay, t } from "./i18n";
import { Icon } from "./Icon";
import { Photo } from "./Photo";

const SOURCE = "/live/live.m3u8";

function Player() {
  const video = useRef<HTMLVideoElement>(null);
  const [muted, setMuted] = useState(true);

  useEffect(() => {
    const element = video.current!;
    let stop = () => element.removeAttribute("src");
    let cancelled = false;
    if (element.canPlayType("application/vnd.apple.mpegurl")) {
      element.src = SOURCE;
    } else {
      import("hls.js").then(({ default: Hls }) => {
        if (cancelled || !Hls.isSupported()) return;
        const hls = new Hls({ liveSyncDurationCount: 2 });
        hls.loadSource(SOURCE);
        hls.attachMedia(element);
        hls.on(Hls.Events.ERROR, (_, data) => {
          if (!data.fatal) return;
          if (data.type === Hls.ErrorTypes.MEDIA_ERROR) hls.recoverMediaError();
          else setTimeout(() => !cancelled && hls.loadSource(SOURCE), 3000);
        });
        stop = () => hls.destroy();
      });
    }
    // iOS pauses the stream in the background: jump back to the present on return.
    const resume = () => {
      if (document.hidden) return;
      if (element.seekable.length) element.currentTime = element.seekable.end(0) - 3;
      element.play().catch(() => null);
    };
    document.addEventListener("visibilitychange", resume);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", resume);
      stop();
    };
  }, []);

  const fullscreen = () => {
    const element = video.current as HTMLVideoElement & { webkitEnterFullscreen?: () => void };
    if (element.requestFullscreen) element.requestFullscreen().catch(() => null);
    else element.webkitEnterFullscreen?.();
  };

  return (
    <>
      <video ref={video} autoPlay playsInline muted={muted} />
      <span className="state">{t("onAir")}</span>
      <div className="controls">
        <button aria-label={t(muted ? "sound" : "mute")} onClick={() => setMuted(!muted)}>
          <Icon name={muted ? "muted" : "sound"} />
        </button>
        <button aria-label={t("fullscreen")} onClick={fullscreen}>
          <Icon name="expand" />
        </button>
      </div>
    </>
  );
}

export function Live() {
  const { user, nameOf, version } = useWazo();
  const [status, setStatus] = useState<Status | null>(null);
  const [visits, setVisits] = useState<Visit[]>([]);

  useEffect(() => {
    const load = () => {
      if (document.hidden) return;
      api<Status>("status").then(setStatus, () => setStatus((s) => s && { ...s, online: false }));
      api<Visit[]>("visits?limit=100").then(setVisits, () => null);
    };
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [version]);

  const today = visits.filter((visit) => visit.started_at >= startOfDay()).length;
  const latest = visits[0];
  const present = latest && Date.now() / 1000 - latest.ended_at < 120;

  return (
    <>
      <section className="window">
        {status?.online && status.live ? (
          <Player />
        ) : (
          status && (
            <div className="notice">
              <h2>{status.configured ? t("offline") : t("noCamera")}</h2>
              <p>{status.configured ? t("offlineHelp") : user.role === "admin" ? t("noCameraHelp") : t("askAdmin")}</p>
              {!status.configured && user.role === "admin" && <a className="primary" href="#settings">{t("addCamera")}</a>}
            </div>
          )
        )}
      </section>
      <section className="recent">
        <h1>{present && latest.species ? `${nameOf(latest.species)} ${t("lastBird")}` : today ? `${count(today, "visitOne", "visitMany")} ${t("today")}` : t("waiting")}</h1>
        {visits.length ? (
          <div className="strip">
            {visits.slice(0, 12).map((visit) => (
              <a key={visit.id} href={`#visit/${visit.id}`}>
                <Photo visit={visit.id} />
                <strong>{nameOf(visit.species)}</strong>
                <time>{moment(visit.started_at)}</time>
              </a>
            ))}
          </div>
        ) : (
          <p>{t("noVisitsHelp")}</p>
        )}
      </section>
    </>
  );
}
