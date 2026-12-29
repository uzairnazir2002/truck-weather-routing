export type XY = [number, number];

export interface Size {
  width: number;
  height: number;
}

export interface Placement {
  /** Index of the point on the line that the label belongs to. */
  index: number;
  /** From that point to the middle of the label, in pixels. */
  offset: XY;
}

interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

const GAP = 12;
const COVERS_LABEL = 10_000;
const OUTSIDE = 1000;
const COVERS_ROAD = 10;
const NEAR_OTHER_ROAD = 40;

const boxAt = ([x, y]: XY, { width, height }: Size): Box => ({
  left: x - width / 2,
  top: y - height / 2,
  right: x + width / 2,
  bottom: y + height / 2,
});

const overlaps = (a: Box, b: Box) =>
  a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

const contains = (box: Box, [x, y]: XY) =>
  x > box.left && x < box.right && y > box.top && y < box.bottom;

/**
 * Chooses a place for one label per line, in screen pixels. It prefers places that cover no other
 * label, stay in view, hide little road, and touch the line where no other line is close.
 */
export function placeLabels(lines: XY[][], sizes: Size[], view: Box): Placement[] {
  const placed: Box[] = [];
  const everyPoint = lines.flat();
  return lines.map((points, line) => {
    const size = sizes[line];
    const others = lines.filter((_, i) => i !== line).flat();
    const [sideways, upright] = [size.width / 2 + GAP, size.height / 2 + GAP];
    const offsets: XY[] = [
      [0, -upright],
      [0, upright],
      [sideways, 0],
      [-sideways, 0],
    ];
    let best: Placement = { index: 0, offset: offsets[0] };
    let lowest = Infinity;
    points.forEach((point, index) => {
      const shared = others.some((q) => Math.hypot(point[0] - q[0], point[1] - q[1]) < GAP * 2);
      for (const offset of offsets) {
        const box = boxAt([point[0] + offset[0], point[1] + offset[1]], size);
        const inView =
          box.left > view.left &&
          box.right < view.right &&
          box.top > view.top &&
          box.bottom < view.bottom;
        const cost =
          placed.filter((other) => overlaps(box, other)).length * COVERS_LABEL +
          (inView ? 0 : OUTSIDE) +
          everyPoint.filter((p) => contains(box, p)).length * COVERS_ROAD +
          (shared ? NEAR_OTHER_ROAD : 0) +
          Math.abs(index / points.length - 0.5); // the middle, if all else is equal
        if (cost < lowest) [lowest, best] = [cost, { index, offset }];
      }
    });
    const at = points[best.index];
    placed.push(boxAt([at[0] + best.offset[0], at[1] + best.offset[1]], size));
    return best;
  });
}
