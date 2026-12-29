import Box from '@mui/material/Box';
import { risk } from '../lib/risk';
import type { TruckRoute } from '../lib/types';

/** The route from start (left) to finish (right), coloured by risk on arrival. */
export function RiskBar({ route }: { route: TruckRoute }) {
  return (
    <Box
      role="img"
      aria-label={`Risk along the route. Worst level: ${risk(route.worst).name}.`}
      sx={{ display: 'flex', height: 10, borderRadius: 1, overflow: 'hidden' }}
    >
      {route.checkpoints.map((c) => (
        <Box
          key={c.mile}
          sx={{ flexGrow: c.miles_covered, flexBasis: 0, bgcolor: risk(c.risk).color }}
        />
      ))}
    </Box>
  );
}
