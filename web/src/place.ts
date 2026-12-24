import type { Box } from "./api";

export type Size = { width: number; height: number };
/** Part of the frame hidden by text, between 0 and 1. */
export type Covered = { right?: number; bottom?: number };
/** A button over the photo, in pixels from the top left corner of the frame. */
export type Button = { left: number; right: number; bottom: number };

const AIR = 0.06;
// A small bird is brought closer, within reason: the photo must stay sharp.
const SMALL = 0.5;
const MAX_ZOOM = 1.8;
const FADE = 0.28;

const between = (value: number, low: number, high: number) => Math.min(Math.max(value, low), high);
/** The edge of the photo melts into the blurred one, without touching the bird if possible. */
const fade = (gap: boolean, room: number) => (gap ? between(room, 0.12, FADE) : 0);

/** Fills the frame with the photo, unless the bird would be cut: then the whole bird wins. */
export function place(photo: Size, box: Box | null, frame: Size, covered: Covered = {}, buttons: Button[] = []) {
  const [left, top, right, bottom] = box ?? [0.5, 0.5, 0.5, 0.5];
  const bird = { width: Math.max(right - left, 0.01) * photo.width, height: Math.max(bottom - top, 0.01) * photo.height };
  const fill = Math.max(frame.width / photo.width, frame.height / photo.height);

  const below = (start: number) => {
    const free = { width: frame.width * (1 - (covered.right ?? 0)), height: frame.height * (1 - (covered.bottom ?? 0)) - start };
    const fit = Math.min((free.width * (1 - 2 * AIR)) / bird.width, (free.height * (1 - 2 * AIR)) / bird.height);
    const scale = box ? Math.min(Math.max(fill, Math.min(fit * SMALL, fill * MAX_ZOOM)), fit) : fill;
    const size = { width: photo.width * scale, height: photo.height * scale };
    const x = free.width / 2 - ((left + right) / 2) * size.width;
    const y = start + free.height / 2 - ((top + bottom) / 2) * size.height;
    // The photo may end under the text, so that the bird is centred in what stays visible.
    // No gap on the left, nor above unless the bird has to come down.
    const lowest = Math.max(start && start + free.height * AIR - top * size.height, 0);
    return {
      ...size,
      left: between(x, Math.min(free.width - size.width, 0), 0),
      top: between(y, Math.min(start + free.height - size.height, 0), lowest),
    };
  };

  let placed = below(0);
  const hidden = buttons.filter(
    (button) =>
      placed.top + top * placed.height < button.bottom &&
      placed.left + left * placed.width < button.right &&
      placed.left + right * placed.width > button.left,
  );
  if (box && hidden.length) placed = below(Math.max(...hidden.map((button) => button.bottom)));
  return {
    ...placed,
    fadeTop: fade(placed.top > 1, top),
    fadeRight: fade(placed.left + placed.width < frame.width - 1, 1 - right),
    fadeBottom: fade(placed.top + placed.height < frame.height - 1, 1 - bottom),
  };
}
