import { heatColor } from './risk';
import type { Corridor } from './types';

const LONG_SIDE_PX = 360;
const NEIGHBOURS = 6;
const COLOR_STEPS = 500;

const latitude = (y: number) => (Math.atan(Math.sinh((y * Math.PI) / 180)) * 180) / Math.PI;

/** Colours for scores 0-5, so drawing a pixel is one array lookup. */
const COLORS = Array.from({ length: COLOR_STEPS }, (_, i) => heatColor((i / COLOR_STEPS) * 5));

/** Scores for every grid point at any moment. Values between two hours are blended. */
export function scoresAt(frames: number[][], hour: number): number[] {
  const last = frames.length - 1;
  const clamped = Math.min(Math.max(hour, 0), last);
  const before = Math.floor(clamped);
  const after = Math.min(before + 1, last);
  const part = clamped - before;
  return frames[before].map((value, i) => value + (frames[after][i] - value) * part);
}

/**
 * Draws the corridor forecast on a canvas that the map stretches over the route.
 *
 * Which grid points affect a pixel, and by how much, never changes for a trip. That work is
 * done once here, so moving the slider only mixes numbers and stays smooth.
 */
export class HeatmapPainter {
  readonly canvas = document.createElement('canvas');
  /** Corners as the map expects them: top left, top right, bottom right, bottom left. */
  readonly corners: [[number, number], [number, number], [number, number], [number, number]];

  private readonly context: CanvasRenderingContext2D;
  private readonly image: ImageData;
  private readonly pixels: Int32Array;
  private readonly fades: Float32Array;
  private readonly sources: Int16Array;
  private readonly weights: Float32Array;

  constructor(private readonly corridor: Corridor) {
    const { points, step } = corridor;
    const xs = points.map((p) => p[0]);
    const ys = points.map((p) => p[1]);
    const [west, east] = [Math.min(...xs) - step, Math.max(...xs) + step];
    const [south, north] = [Math.min(...ys) - step, Math.max(...ys) + step];
    this.corners = [
      [west, latitude(north)],
      [east, latitude(north)],
      [east, latitude(south)],
      [west, latitude(south)],
    ];

    const scale = LONG_SIDE_PX / Math.max(east - west, north - south);
    const width = Math.max(2, Math.round((east - west) * scale));
    const height = Math.max(2, Math.round((north - south) * scale));
    this.canvas.width = width;
    this.canvas.height = height;
    this.context = this.canvas.getContext('2d')!;
    this.image = this.context.createImageData(width, height);

    const grid = new Map(points.map((p, i) => [this.key(p[0], p[1]), i]));
    const pixels: number[] = [];
    const fades: number[] = [];
    const sources: number[] = [];
    const weights: number[] = [];

    for (let row = 0; row < height; row++) {
      for (let column = 0; column < width; column++) {
        const x = west + (column + 0.5) / scale;
        const y = north - (row + 0.5) / scale;
        const near: { index: number; distance: number }[] = [];
        for (let dx = -1; dx <= 1; dx++) {
          for (let dy = -1; dy <= 1; dy++) {
            const index = grid.get(this.key(x + dx * step, y + dy * step));
            if (index === undefined) continue;
            const distance = Math.hypot(points[index][0] - x, points[index][1] - y) / step;
            near.push({ index, distance });
          }
        }
        near.sort((a, b) => a.distance - b.distance);
        if (!near.length || near[0].distance > 1.1) continue;
        const nearest = near.slice(0, NEIGHBOURS);
        const raw = nearest.map(({ distance }) => Math.exp(-2.4 * distance * distance));
        const total = raw.reduce((a, b) => a + b, 0);
        for (let k = 0; k < NEIGHBOURS; k++) {
          sources.push(nearest[k]?.index ?? 0);
          weights.push(k < raw.length ? raw[k] / total : 0);
        }
        pixels.push((row * width + column) * 4);
        fades.push(Math.min(1, total / 0.75)); // soft edge where few grid points are near
      }
    }
    this.pixels = Int32Array.from(pixels);
    this.fades = Float32Array.from(fades);
    this.sources = Int16Array.from(sources);
    this.weights = Float32Array.from(weights);
  }

  private key(x: number, y: number) {
    return `${Math.round(x / this.corridor.step)},${Math.round(y / this.corridor.step)}`;
  }

  /** Draws any moment from hour 0 to 48. */
  draw(hour: number) {
    const scores = scoresAt(this.corridor.frames, hour);
    const { data } = this.image;
    for (let p = 0; p < this.pixels.length; p++) {
      let score = 0;
      for (let k = 0; k < NEIGHBOURS; k++) {
        score += scores[this.sources[p * NEIGHBOURS + k]] * this.weights[p * NEIGHBOURS + k];
      }
      const color = COLORS[Math.min(COLOR_STEPS - 1, Math.floor((score / 5) * COLOR_STEPS))];
      const at = this.pixels[p];
      data[at] = color[0];
      data[at + 1] = color[1];
      data[at + 2] = color[2];
      data[at + 3] = 255 * color[3] * this.fades[p];
    }
    this.context.putImageData(this.image, 0, 0);
  }
}
