import { type CSSProperties, useLayoutEffect, useRef, useState } from "react";
import type { Box } from "./api";
import { type Button, type Covered, type Size, place } from "./place";

/** Shrinks the photo to a few pixels, then stretches it: a CSS blur froze the opening for a second. */
function blur(image: HTMLImageElement, target: HTMLCanvasElement) {
  const small = document.createElement("canvas");
  small.width = 6;
  small.height = Math.max(Math.round((6 * image.naturalHeight) / image.naturalWidth), 1);
  small.getContext("2d")!.drawImage(image, 0, 0, small.width, small.height);
  target.width = small.width * 24;
  target.height = small.height * 24;
  const context = target.getContext("2d")!;
  context.imageSmoothingQuality = "high";
  context.drawImage(small, 0, 0, target.width, target.height);
}

type Props = { light: string; full: string; box: Box | null; covered?: Covered };

/** A photo framed on its bird. The light version shows at once, the sharp one melts over it. */
export function Framed({ light, full, box, covered }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const backdrop = useRef<HTMLCanvasElement>(null);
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
      <canvas className="blurred" ref={backdrop} aria-hidden="true" />
      <div className="photo" style={style}>
        <img
          src={light}
          alt=""
          onLoad={(event) => {
            const image = event.currentTarget;
            blur(image, backdrop.current!);
            setPhoto({ width: image.naturalWidth, height: image.naturalHeight });
          }}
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
