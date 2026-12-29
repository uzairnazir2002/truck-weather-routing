import { describe, expect, it } from 'vitest';
import { worstStretch } from '../components/routeLabel';
import { errorMessage } from './api';
import { duration, wallClockNow } from './format';
import { scoresAt } from './heatmap';
import { placeLabels, type XY } from './labels';
import { positionAt, riskSegments } from './path';
import { heatColor, RISKS } from './risk';
import type { TruckRoute } from './types';

const path: [number, number][] = [
  [-100, 40],
  [-99, 40],
  [-98, 40],
];

describe('positionAt', () => {
  it('finds a point between two others and stops at the ends', () => {
    expect(positionAt(path, [0, 10, 20], 5)).toEqual([-99.5, 40]);
    expect(positionAt(path, [0, 10, 20], -5)).toEqual([-100, 40]);
    expect(positionAt(path, [0, 10, 20], 99)).toEqual([-98, 40]);
  });
});

describe('riskSegments', () => {
  it('covers the whole route without gaps', () => {
    const checkpoint = (miles_covered: number, risk: number) => ({ miles_covered, risk });
    const route = {
      path,
      path_miles: [0, 10, 20],
      checkpoints: [checkpoint(5, 0), checkpoint(10, 3), checkpoint(5, 1)],
    } as unknown as TruckRoute;
    const segments = riskSegments(route);
    expect(segments.map((s) => s.risk)).toEqual([0, 3, 1]);
    expect(segments[0].line[0]).toEqual([-100, 40]);
    expect(segments[0].line.at(-1)).toEqual(segments[1].line[0]);
    expect(segments[1].line).toContainEqual([-99, 40]);
    expect(segments[2].line.at(-1)).toEqual([-98, 40]);
  });
});

describe('placeLabels', () => {
  it('keeps labels apart, in view and off the roads', () => {
    const road = (y: number): XY[] => Array.from({ length: 41 }, (_, i) => [i * 10, y]);
    const lines = [road(100), road(130), road(160)];
    const size = { width: 120, height: 40 };
    const view = { left: 0, top: 0, right: 400, bottom: 300 };
    const boxes = placeLabels(lines, [size, size, size], view).map(({ index, offset }, i) => {
      const [x, y] = [lines[i][index][0] + offset[0], lines[i][index][1] + offset[1]];
      return { left: x - 60, right: x + 60, top: y - 20, bottom: y + 20 };
    });
    for (const [i, a] of boxes.entries()) {
      expect(a.left >= 0 && a.right <= 400 && a.top >= 0 && a.bottom <= 300).toBe(true);
      for (const b of boxes.slice(i + 1)) {
        const apart =
          a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top;
        expect(apart).toBe(true);
      }
    }
    expect(boxes[0].bottom).toBeLessThan(100);
    expect(boxes[2].top).toBeGreaterThan(160);
  });
});

describe('worstStretch', () => {
  it('names the worst level on the route', () => {
    const miles_by_risk = { low: 500, moderate: 138, high: 50, severe: 0, no_travel: 0 };
    expect(worstStretch({ worst: 2, miles_by_risk } as unknown as TruckRoute)).toBe('High 50 mi');
  });
});

describe('heatColor', () => {
  it('uses the exact colour of a level at its lower limit', () => {
    RISKS.forEach(({ color }, level) => {
      const hex = heatColor(level)
        .slice(0, 3)
        .map((c) => Math.round(c).toString(16).padStart(2, '0'));
      expect(`#${hex.join('')}`).toBe(color);
    });
  });
});

describe('scoresAt', () => {
  it('blends between hours and never leaves the forecast', () => {
    const frames = [[0], [2], [4]];
    expect(scoresAt(frames, 0.5)).toEqual([1]);
    expect(scoresAt(frames, -0.01)).toEqual([0]);
    expect(scoresAt(frames, 99)).toEqual([4]);
  });
});

describe('format', () => {
  it('writes durations and rounds the hour correctly', () => {
    expect(duration(3599)).toBe('1 h 0 min');
    expect(duration(600)).toBe('10 min');
  });

  it('gives the time at the origin, rounded up to a quarter hour', () => {
    const now = Date.UTC(2027, 0, 2, 14, 1);
    expect(wallClockNow('America/Chicago', now)).toBe('2027-01-02T08:15');
  });
});

describe('errorMessage', () => {
  it('finds the message in nested server errors', () => {
    expect(errorMessage({ departure: ['Departure is in the past.'] })).toBe(
      'Departure is in the past.',
    );
    expect(errorMessage(null)).toBeNull();
  });
});
