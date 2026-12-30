import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Link from '@mui/material/Link';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { memo } from 'react';
import type { Plan } from '../lib/types';
import { CheckpointTable } from './CheckpointTable';
import { RouteCard } from './RouteCard';

interface Props {
  plan: Plan;
  selectedId: number | null;
  checkpoint: number | null;
  onSelectRoute: (id: number) => void;
  onSelectCheckpoint: (index: number) => void;
}

/** Memoised so that playing the forecast does not redraw the cards and table every frame. */
export const Results = memo(function Results(props: Props) {
  const { plan, selectedId, checkpoint, onSelectRoute, onSelectCheckpoint } = props;
  const selected = plan.routes.find((r) => r.id === selectedId);

  return (
    <Stack spacing={1.5}>
      <Alert severity={plan.travel_advised ? 'success' : 'error'} icon={false}>
        {plan.reason}
      </Alert>
      {plan.routes.map((route) => (
        <RouteCard
          key={route.id}
          route={route}
          recommended={route.id === plan.recommended_id && plan.travel_advised}
          selected={route.id === selectedId}
          onSelect={() => onSelectRoute(route.id)}
        />
      ))}
      {plan.routes.length < 3 && (
        <Typography variant="body2" color="text.secondary">
          No other route between these places is different enough and quick enough to suggest.
        </Typography>
      )}
      {!plan.routes[0].truck_profile && (
        <Typography variant="body2" color="text.secondary">
          The truck routing service could not plan this trip, so times use car speeds.
        </Typography>
      )}
      {selected && (
        <Box>
          <Typography component="h2" variant="h2" sx={{ mt: 1 }}>
            Checkpoints on the selected route
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>
            Wind in mph, rain and snow in inches per hour. Arrival times are local to each point and
            do not include rest breaks. Weather data by{' '}
            <Link href="https://open-meteo.com/" target="_blank" rel="noopener">
              Open-Meteo
            </Link>
            .
          </Typography>
          <Box sx={{ overflowX: 'auto' }}>
            <CheckpointTable
              checkpoints={selected.checkpoints}
              active={checkpoint}
              onSelect={onSelectCheckpoint}
            />
          </Box>
        </Box>
      )}
    </Stack>
  );
});
