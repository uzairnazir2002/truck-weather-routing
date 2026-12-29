import type { Corridor, Place, Plan, TripRequest } from './types';

/** Finds the first readable message in a Django REST Framework error body. */
export function errorMessage(body: unknown): string | null {
  if (typeof body === 'string') return body;
  if (Array.isArray(body)) return body.map(errorMessage).find(Boolean) ?? null;
  if (body && typeof body === 'object') return errorMessage(Object.values(body));
  return null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/${path}`, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new Error('Could not reach the server. Check your connection and try again.');
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(errorMessage(body) ?? 'Something went wrong. Please try again.');
  }
  return body as T;
}

const post = <T>(path: string, trip: TripRequest, signal: AbortSignal) =>
  request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(trip),
    signal,
  });

export const fetchPlan = (trip: TripRequest, signal: AbortSignal) =>
  post<Plan>('plan', trip, signal);

export const fetchCorridor = (trip: TripRequest, signal: AbortSignal) =>
  post<Corridor>('corridor', trip, signal);

export const searchPlaces = (query: string, signal: AbortSignal) =>
  request<Place[]>(`places?q=${encodeURIComponent(query)}`, { signal });

export const fetchTimezone = (place: Place, signal: AbortSignal) =>
  request<{ timezone: string }>(`timezone?lat=${place.lat}&lon=${place.lon}`, { signal });
