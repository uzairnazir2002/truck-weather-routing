export type RiskLevel = 0 | 1 | 2 | 3 | 4;

export interface Place {
  label: string;
  lat: number;
  lon: number;
}

export interface TripRequest {
  origin: Place;
  destination: Place;
  /** Wall-clock time at the origin, e.g. 2027-01-02T08:00. */
  departure: string;
  load_lb: number;
  interval_mi: number;
}

export interface Checkpoint {
  mile: number;
  miles_covered: number;
  lat: number;
  lon: number;
  eta: string;
  timezone: string;
  wind_mph: number;
  gust_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  risk: RiskLevel;
  cause: 'wind' | 'rain' | 'snow' | null;
}

export interface TruckRoute {
  id: number;
  roads: string[];
  distance_mi: number;
  duration_s: number;
  truck_profile: boolean;
  /** [lon, lat] pairs, with the miles and driving seconds at each one. */
  path: [number, number][];
  path_miles: number[];
  path_seconds: number[];
  checkpoints: Checkpoint[];
  miles_by_risk: Record<'low' | 'moderate' | 'high' | 'severe' | 'no_travel', number>;
  average_risk: number;
  worst: RiskLevel;
}

export interface Plan {
  departure: string;
  load_lb: number;
  interval_mi: number;
  /** Best first. */
  routes: TruckRoute[];
  recommended_id: number;
  travel_advised: boolean;
  reason: string;
}

export interface Corridor {
  departure: string;
  step: number;
  /** [x, y] in Web Mercator degrees. */
  points: [number, number][];
  /** frames[hour][point]: 0-4.99, where the whole part is the risk level. */
  frames: number[][];
}
