import { useCallback, useRef, useState } from 'react';
import { fetchCorridor, fetchPlan } from './lib/api';
import type { Corridor, Plan, TripRequest } from './lib/types';

interface State {
  trip: TripRequest | null;
  plan: Plan | null;
  corridor: Corridor | null;
  loading: 'plan' | 'corridor' | null;
  planError: string | null;
  corridorError: string | null;
}

const EMPTY: State = {
  trip: null,
  plan: null,
  corridor: null,
  loading: null,
  planError: null,
  corridorError: null,
};

/** Loads the routes first, so the answer appears early, and then the heavier heatmap. */
export function usePlanner() {
  const [state, setState] = useState(EMPTY);
  const active = useRef<AbortController | null>(null);

  const loadCorridor = useCallback(async (trip: TripRequest, signal: AbortSignal) => {
    setState((s) => ({ ...s, loading: 'corridor', corridorError: null }));
    try {
      const corridor = await fetchCorridor(trip, signal);
      if (!signal.aborted) setState((s) => ({ ...s, corridor, loading: null }));
    } catch (error) {
      if (!signal.aborted) {
        setState((s) => ({ ...s, loading: null, corridorError: (error as Error).message }));
      }
    }
  }, []);

  const start = useCallback(() => {
    active.current?.abort();
    active.current = new AbortController();
    return active.current.signal;
  }, []);

  const submit = useCallback(
    async (trip: TripRequest) => {
      const signal = start();
      setState({ ...EMPTY, trip, loading: 'plan' });
      try {
        const plan = await fetchPlan(trip, signal);
        if (signal.aborted) return;
        setState((s) => ({ ...s, plan }));
        await loadCorridor(trip, signal);
      } catch (error) {
        if (!signal.aborted) {
          setState((s) => ({ ...s, loading: null, planError: (error as Error).message }));
        }
      }
    },
    [loadCorridor, start],
  );

  const retryCorridor = useCallback(() => {
    if (state.trip) void loadCorridor(state.trip, start());
  }, [loadCorridor, start, state.trip]);

  return { ...state, submit, retryCorridor };
}
