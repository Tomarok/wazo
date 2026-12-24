import { type CSSProperties, useLayoutEffect, useRef, useState } from "react";
import type { Box } from "./api";
import { type Button, type Covered, type Size, place } from "./place";

type Placed = Size & { left: number; top: number };
const CELLS = 8;
const COARSE = 6;

/** Fills the frame around the photo by stretching its blurred edges. A CSS blur froze the opening for a second. */
function extend(image: HTMLImageElement, target: HTMLCanvasElement, frame: Size, placed: Placed) {
  const small = document.createElement("canvas");
  small.width = small.height = CELLS;
  small.getContext("2d")!.drawImage(image, 0, 0, CELLS, CELLS);
  target.width = Math.ceil(frame.width / COARSE);
  target.height = Math.ceil(frame.height / COARSE);
  const context = target.getContext("2d")!;
  context.imageSmoothingQuality = "high";
  // Before, over and after the photo, in each direction: start and length in the small image, then in the frame.
  const slices = (start: number, length: number, end: number) => [
    [0, 1, 0, start],
    [0, CELLS, start, length],
    [CELLS - 1, 1, start + length, end - start - length],
  ];
  for (const [x, width, toX, toWidth] of slices(placed.left, placed.width, frame.width)) {
    for (const [y, height, toY, toHeight] of slices(placed.top, placed.height, frame.height)) {
      if (toWidth <= 0 || toHeight <= 0) continue;
      // One pixel of overlap, so that no line shows between two parts.
      context.drawImage(small, x, y, width, height, toX / COARSE, toY / COARSE, toWidth / COARSE + 1, toHeight / COARSE + 1);
    }
  }
  // Stretched far below the photo, its edge would turn into stripes: it goes dark instead.
  const bottom = placed.top + placed.height;
  if (frame.height - bottom > 1) {
    const from = (bottom - placed.height * 0.15) / COARSE;
    const shade = context.createLinearGradient(0, from, 0, Math.min(from + frame.height * 0.4 / COARSE, target.height));
    shade.addColorStop(0, "rgb(16 18 17 / 0)");
    shade.addColorStop(1, "rgb(16 18 17)");
    context.fillStyle = shade;
    context.fillRect(0, 0, target.width, target.height);
  }
}

type Props = { light: string; full: string; box: Box | null; covered?: Covered };

/** A photo framed on its bird. The light version shows at once, the sharp one melts over it. */
export function Framed({ light, full, box, covered }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const backdrop = useRef<HTMLCanvasElement>(null);
  const [room, setRoom] = useState<(Size & { buttons: Button[] }) | null>(null);
  const [photo, setPhoto] = useState<HTMLImageElement | null>(null);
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
  const found = room && photo && place({ width: photo.naturalWidth, height: photo.naturalHeight }, box, room, covered, room.buttons);
  useLayoutEffect(() => {
    if (found) extend(photo, backdrop.current!, room, found);
  }, [photo, room, found?.left, found?.top, found?.width]);
  if (found) {
    const { fadeTop, fadeRight, fadeBottom, ...placed } = found;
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
          onLoad={(event) => setPhoto(event.currentTarget)}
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
