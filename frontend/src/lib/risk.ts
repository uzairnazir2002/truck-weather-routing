import type { RiskLevel } from './types';

export const RISKS: { name: string; color: string; text: string }[] = [
  { name: 'Low', color: '#2f9e73', text: '#1f6e50' },
  { name: 'Moderate', color: '#f2b705', text: '#7a5a00' },
  { name: 'High', color: '#ef7d14', text: '#9a4a00' },
  { name: 'Severe', color: '#d3292f', text: '#a81c22' },
  { name: 'No Travel', color: '#5b1a70', text: '#5b1a70' },
];

export const risk = (level: RiskLevel) => RISKS[level];

const RGB = RISKS.map(({ color }) => [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16))) as [
  number,
  number,
  number,
][];

/** Heatmap colour. Each level keeps its own colour and blends into the next near its limit. */
export function heatColor(score: number): [number, number, number, number] {
  const level = Math.min(Math.max(Math.floor(score), 0), 4);
  const next = Math.min(level + 1, 4);
  const blend = Math.max(0, (score - level - 0.6) / 0.4);
  const [r, g, b] = RGB[level].map((c, i) => c + (RGB[next][i] - c) * blend);
  const strength = 0.26 + 0.38 * Math.min(score / 1.5, 1);
  return [r, g, b, strength];
}
