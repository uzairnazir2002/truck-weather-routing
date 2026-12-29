import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { lazy, Suspense, useCallback, useEffect, useState } from 'react';
import { ForecastSlider } from './components/ForecastSlider';
import { MapBoundary } from './components/MapBoundary';
import { Results } from './components/Results';
import { TripForm } from './components/TripForm';
import { usePlanner } from './usePlanner';

// The map library is large, so the form appears first and the map loads after it.
const RouteMap = lazy(() => import('./components/RouteMap'));

export function App() {
  const planner = usePlanner();
  const { plan, corridor, loading } = planner;
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [checkpoint, setCheckpoint] = useState<number | null>(null);
  const [hour, setHour] = useState(0);

  useEffect(() => {
    setSelectedId(plan?.recommended_id ?? null);
    setCheckpoint(null);
    setHour(0);
  }, [plan]);

  const selectRoute = useCallback((id: number) => {
    setSelectedId(id);
    setCheckpoint(null);
  }, []);

  return (
    <Box
      sx={{
        display: 'grid',
        height: { md: '100dvh' },
        gridTemplateColumns: { md: '420px minmax(0, 1fr)' },
        gridTemplateRows: { xs: 'auto 75dvh auto', md: 'minmax(0, 1fr)' },
        gridTemplateAreas: { xs: '"form" "map" "results"', md: '"panel map"' },
      }}
    >
      {/* One scrolling panel on wide screens; on phones the map sits between form and results. */}
      <Box sx={{ display: { xs: 'contents', md: 'block' }, gridArea: 'panel', overflowY: 'auto' }}>
        <Box sx={{ gridArea: 'form', p: 2.5, bgcolor: 'background.paper' }}>
          <Typography variant="h1" sx={{ mb: 2 }}>
            Weather-Aware Truck Routing
          </Typography>
          <TripForm busy={loading === 'plan'} onSubmit={planner.submit} />
        </Box>

        <Box
          sx={{
            gridArea: 'results',
            p: 2.5,
            borderTop: '1px solid',
            borderColor: 'divider',
          }}
        >
          {planner.planError && <Alert severity="error">{planner.planError}</Alert>}
          {loading === 'plan' && (
            <Stack spacing={1.5} role="status" aria-label="Finding routes and checking the weather">
              <Typography color="text.secondary">
                Finding three routes and checking the weather
              </Typography>
              {[0, 1, 2].map((i) => (
                <Skeleton key={i} variant="rounded" height={128} />
              ))}
            </Stack>
          )}
          {!plan && !loading && !planner.planError && (
            <Typography color="text.secondary">
              Enter a trip to compare three routes. Each one is checked against the forecast for the
              time your truck will reach each point.
            </Typography>
          )}
          {plan && (
            <Results
              plan={plan}
              selectedId={selectedId}
              checkpoint={checkpoint}
              onSelectRoute={selectRoute}
              onSelectCheckpoint={setCheckpoint}
            />
          )}
        </Box>
      </Box>

      <Box component="main" sx={{ gridArea: 'map', position: 'relative' }}>
        <MapBoundary>
          <Suspense fallback={null}>
            <RouteMap
              plan={plan}
              corridor={corridor}
              selectedId={selectedId}
              checkpoint={checkpoint}
              hour={hour}
              onSelectRoute={selectRoute}
              onSelectCheckpoint={setCheckpoint}
            />
          </Suspense>
        </MapBoundary>
        {plan && (
          <Box
            sx={{
              position: 'absolute',
              left: 12,
              right: 12,
              bottom: 32,
              maxWidth: 760,
              mx: 'auto',
            }}
          >
            <ForecastSlider
              hour={hour}
              departure={plan.departure}
              timeZone={plan.routes[0].checkpoints[0].timezone}
              loading={loading === 'corridor'}
              error={planner.corridorError}
              onChange={setHour}
              onRetry={planner.retryCorridor}
            />
          </Box>
        )}
      </Box>
    </Box>
  );
}
