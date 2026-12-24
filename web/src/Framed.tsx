import { type CSSProperties, useLayoutEffect, useRef, useState } from "react";
import type { Box } from "./api";
import { type Button, type Covered, type Size, place } from "./place";

type Props = { light: string; full: string; box: Box | null; covered?: Covered };

/** A photo framed on its bird. The light version shows at once, the sharp one melts over it. */
export function Framed({ light, full, box, covered }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const [room, setRoom] = useState<(Size & { buttons: Button[] }) | null>(null);
  const [photo, setPhoto] = useState<Size | null>(null);
  const [sharp, setSharp] = useState("");
  useLayoutEffect(() => {
    const element = frame.current!;
    const measure = () => {
      // The opening scales the frame around its centre: its real size and corner are needed.
      const scaled = element.getBoundingClientRect();
      const { clientWidth: width, clientHeight: height } = element;
      const left = scaled.left + (scaled.width - width) / 2;
      const top = scaled.top + (scaled.height - height) / 2;
      const over = element.closest(".hero, .about")?.querySelectorAll(".square") ?? [];
      const buttons = [...over].map((button) => {
        const place = button.getBoundingClientRect();
        return { left: place.left - left, right: place.right - left, bottom: place.bottom - top };
      });
      setRoom({ width, height, buttons });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  let style: CSSProperties = { visibility: "hidden" };
  if (room && photo) {
    const { fadeTop, fadeRight, fadeBottom, ...placed } = place(photo, box, room, covered, room.buttons);
    const fades = { "--fade-top": `${fadeTop * 100}%`, "--fade-right": `${fadeRight * 100}%`, "--fade-bottom": `${fadeBottom * 100}%` };
    style = { ...placed, ...fades } as CSSProperties;
  }
  return (
    <div className="framed" ref={frame}>
      <img className="blurred" src={light} alt="" />
      <div className="photo" style={style}>
        <img
          src={light}
          alt=""
          onLoad={(event) => setPhoto({ width: event.currentTarget.naturalWidth, height: event.currentTarget.naturalHeight })}
        />
        <img
          className={sharp === full ? "sharp ready" : "sharp"}
          src={full}
          alt=""
          // Decoded first, otherwise the fade starts with a jump.
          onLoad={(event) => event.currentTarget.decode().catch(() => null).then(() => setSharp(full))}
        />
      </div>
    </div>
  );
}
