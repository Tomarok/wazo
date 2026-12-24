import { type RefObject, useEffect, useRef, useState } from "react";
import { type Day, type Status, type Visit, api } from "./api";
import { useWazo } from "./App";
import { startOfDay, t } from "./i18n";
import { Icon } from "./Icon";
import { Photo } from "./Photo";
import { go } from "./navigation";
import { atFeeder } from "./sentence";
import { Timeline } from "./Timeline";
import { VisitGroup, groupVisits } from "./VisitGroup";

const SOURCE = "/live/live.m3u8";

type PlayerProps = {
  video: RefObject<HTMLVideoElement | null>;
  muted: boolean;
  onMuted: (muted: boolean) => void;
  leave: () => void;
};

function Player({ video, muted, onMuted, leave }: PlayerProps) {
  const left = useRef(leave);
  left.current = leave;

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
  }, [video]);

  // The system player has its own buttons. iOS pauses the video on the way out.
  useEffect(() => {
    const element = video.current!;
    const change = () => {
      element.controls = document.fullscreenElement === element;
      if (!element.controls) exit();
    };
    const exit = () => {
      left.current();
      element.play().catch(() => null);
      setTimeout(() => element.paused && element.play().catch(() => null), 500);
    };
    element.addEventListener("fullscreenchange", change);
    element.addEventListener("webkitendfullscreen", exit);
    return () => {
      element.removeEventListener("fullscreenchange", change);
      element.removeEventListener("webkitendfullscreen", exit);
    };
  }, [video]);

  return <video ref={video} autoPlay playsInline muted={muted} onVolumeChange={(event) => onMuted(event.currentTarget.muted)} />;
}

const INTRO = 5_000;
const AWAY = 5 * 60_000;
// Kept with the tab: a reload is not a new opening of the app.
const INTRO_END = "wazo:intro";
let introEnd = Number(sessionStorage.getItem(INTRO_END));
const introduce = () => {
  introEnd = Date.now() + INTRO;
  sessionStorage.setItem(INTRO_END, String(introEnd));
};

/** True for the first seconds after the app is opened, or brought back after a while. */
function useIntro(ready: boolean) {
  const [open, setOpen] = useState(() => !introEnd || Date.now() < introEnd);
  useEffect(() => {
    if (!ready) return;
    let timer = 0;
    let hiddenAt = 0;
    const start = () => {
      clearTimeout(timer);
      const left = introEnd - Date.now();
      setOpen(left > 0);
      if (left > 0) timer = window.setTimeout(() => setOpen(false), left);
    };
    const back = () => {
      // Videos and notifications also hide the page for a moment.
      if (document.hidden) hiddenAt = Date.now();
      else if (hiddenAt && Date.now() - hiddenAt > AWAY) {
        introduce();
        start();
      }
    };
    if (!introEnd) introduce();
    start();
    document.addEventListener("visibilitychange", back);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", back);
    };
  }, [ready]);
  return open;
}

/** Home and live screens. They share one player, so the picture never restarts between them. */
export function Watch({ live }: { live: boolean }) {
  const { user, nameOf, version } = useWazo();
  const video = useRef<HTMLVideoElement>(null);
  const [muted, setMuted] = useState(true);
  const [status, setStatus] = useState<Status | null>(null);
  const [day, setDay] = useState<Day | null>(null);
  const [visits, setVisits] = useState<Visit[]>([]);

  useEffect(() => {
    const load = () => {
      if (document.hidden) return;
      api<Status>("status").then(setStatus, () => setStatus((s) => s && { ...s, online: false }));
      // Shown together: the sentence of the home screen needs both.
      Promise.all([api<Day>(`day?since=${startOfDay()}`), api<Visit[]>("visits?limit=12")]).then(
        ([today, latest]) => {
          setDay(today);
          setVisits(latest);
        },
        () => null,
      );
    };
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [version]);
  useEffect(() => {
    if (!live) setMuted(true);
  }, [live]);

  // Must run inside the tap itself: browsers refuse full screen otherwise.
  const fullscreen = () => {
    const element = video.current as (HTMLVideoElement & { webkitEnterFullscreen?: () => void }) | null;
    const fallback = () => {
      go("live");
    };
    try {
      if (element?.webkitEnterFullscreen) element.webkitEnterFullscreen();
      else if (element?.requestFullscreen) element.requestFullscreen().catch(fallback);
      else fallback();
    } catch {
      fallback(); // iPhone refuses until the first picture has arrived.
    }
  };

  const playing = !!status?.online && status.live;
  const latest = visits[0];
  const present = latest?.species && Date.now() / 1000 - latest.ended_at < 120;
  const bird = day?.bird;
  const intro = useIntro(!!bird);
  return (
    <div className={live ? "watch is-live" : "watch is-home"}>
      <div className="stage">
        {live && (
          <div className="bar">
            <a className="back" href="#home" aria-label={t("back")}><Icon name="back" /></a>
            <h1 className="on-air">{playing && <span className="dot" />}{t(playing ? "onAir" : "live")}</h1>
            {playing && <button className="back" aria-label={t("fullscreen")} onClick={fullscreen}><Icon name="expand" /></button>}
          </div>
        )}
        <section className="window" key="window">
          {playing ? (
            <Player video={video} muted={muted} onMuted={setMuted} leave={() => !live && setMuted(true)} />
          ) : (
            status && (
              <div className="notice">
                <h2>{t(status.configured ? "offline" : "noCamera")}</h2>
                <p>{status.configured ? t("offlineHelp") : t(user.role === "admin" ? "noCameraHelp" : "askAdmin")}</p>
                {!status.configured && user.role === "admin" && <a className="secondary" href="#settings/camera">{t("addCamera")}</a>}
              </div>
            )
          )}
          {!live && playing && <button className="cover" aria-label={t("fullscreen")} onClick={fullscreen} />}
        </section>
        {live && day && <Timeline starts={day.starts} />}
        {!live && bird && (
          <a className="day-bird" inert={!intro} href={`#visit/${bird.visit}`}>
            <Photo visit={bird.visit} />
            <span><small>{t("birdOfDay")}</small>{nameOf(bird.species)}</span>
            <Icon name="info" />
          </a>
        )}
      </div>
      {live ? (
        <section className="feed">
          <h2>{t("latest")}</h2>
          {visits.length ? groupVisits(visits).map((group, i) => <VisitGroup key={group[0].id} visits={group} latest={!i} />) : <p>{t("noVisitsHelp")}</p>}
          {playing && (
            <button className="primary float" onClick={() => setMuted(!muted)}>
              <Icon name={muted ? "muted" : "sound"} />{t(muted ? "sound" : "mute")}
            </button>
          )}
        </section>
      ) : (
        <section className="sheet">
          <p className="hello">{t("hello")} {user.name}{"\u00a0"}!</p>
          <h1>
            {present
              ? atFeeder(nameOf(latest.species))
              : day?.visits
                ? `${day.visits} ${t(day.visits > 1 ? "dayMany" : "dayOne")}`
                : day
                  ? t("waiting")
                  : "\u00a0"}
          </h1>
          <a className="primary" href="#live"><span className="dot" />{t("watch")}</a>
          <div className="pair">
            <a className="secondary" href="#species"><Icon name="species" />{t("species")}</a>
            <a className="secondary" href="#settings"><Icon name="settings" />{t("settings")}</a>
          </div>
          <a className="all" href="#visits"><Icon name="up" />{t("allVisits")}<Icon name="up" /></a>
        </section>
      )}
    </div>
  );
}
