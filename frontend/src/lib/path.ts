import type { TruckRoute } from './types';

type Position = [number, number];

/** Index of the first value greater than x, for a sorted list. */
function upperBound(values: number[], x: number): number {
  let low = 0;
  let high = values.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (values[middle] <= x) low = middle + 1;
    else high = middle;
  }
  return low;
}

/** Position on a path where `measure` (miles or seconds along it) equals x. */
export function positionAt(path: Position[], measure: number[], x: number): Position {
  const i = upperBound(measure, x);
  if (i === 0) return path[0];
  if (i >= path.length) return path[path.length - 1];
  const part = (x - measure[i - 1]) / (measure[i] - measure[i - 1]);
  const [a, b] = [path[i - 1], path[i]];
  return [a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part];
}

/** Splits a route into the stretch of road each checkpoint stands for. */
export function riskSegments(route: TruckRoute) {
  const { path, path_miles, checkpoints } = route;
  let from = 0;
  return checkpoints.map((checkpoint, index) => {
    const isLast = index === checkpoints.length - 1;
    const to = isLast ? path_miles[path_miles.length - 1] : from + checkpoint.miles_covered;
    const inside = path.filter((_, i) => path_miles[i] > from && path_miles[i] < to);
    const line = [positionAt(path, path_miles, from), ...inside, positionAt(path, path_miles, to)];
    from = to;
    return { risk: checkpoint.risk, line };
  });
}

/** Evenly spaced points along a route, from start to finish. */
export function evenPoints(route: Pick<TruckRoute, 'path' | 'path_miles'>, count: number) {
  const total = route.path_miles[route.path_miles.length - 1];
  return Array.from({ length: count }, (_, i) =>
    positionAt(route.path, route.path_miles, (total * i) / (count - 1)),
  );
}
