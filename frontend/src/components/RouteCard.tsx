import Box from '@mui/material/Box';
import ButtonBase from '@mui/material/ButtonBase';
import Typography from '@mui/material/Typography';
import { duration, localTime, miles } from '../lib/format';
import { RISKS } from '../lib/risk';
import type { TruckRoute } from '../lib/types';
import { RiskBar } from './RiskBar';

interface Props {
  route: TruckRoute;
  recommended: boolean;
  selected: boolean;
  onSelect: () => void;
}

export function RouteCard({ route, recommended, selected, onSelect }: Props) {
  const arrival = route.checkpoints[route.checkpoints.length - 1];
  const byLevel = Object.values(route.miles_by_risk);

  return (
    <ButtonBase
      onClick={onSelect}
      aria-pressed={selected}
      sx={{
        display: 'block',
        width: '100%',
        textAlign: 'left',
        p: 1.75,
        borderRadius: 1,
        border: '1px solid',
        borderColor: selected ? 'primary.main' : 'divider',
        boxShadow: selected ? (t) => `inset 0 0 0 1px ${t.palette.primary.main}` : 'none',
        bgcolor: 'background.paper',
        '&:hover': { borderColor: 'primary.main' },
        '&.Mui-focusVisible': { outline: '3px solid #f2b705', outlineOffset: 2 },
      }}
    >
      <Box sx={{ display: 'flex', justifyContent: 'space-between', gap: 1 }}>
        <Typography sx={{ fontWeight: 700 }}>via {route.roads.join(', ')}</Typography>
        {recommended && (
          <Typography
            component="span"
            sx={{
              alignSelf: 'flex-start',
              flexShrink: 0,
              px: 1,
              py: 0.25,
              borderRadius: 0.75,
              bgcolor: 'primary.main',
              color: 'primary.contrastText',
              fontSize: '0.78rem',
              fontWeight: 600,
            }}
          >
            Recommended
          </Typography>
        )}
      </Box>
      <Typography sx={{ mt: 0.25, fontVariantNumeric: 'tabular-nums' }}>
        {duration(route.duration_s)}, {miles(route.distance_mi)}
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
        Arrives {localTime(arrival.eta, arrival.timezone)}
      </Typography>
      <RiskBar route={route} />
      <Box sx={{ display: 'flex', flexWrap: 'wrap', columnGap: 1.75, rowGap: 0.25, mt: 0.75 }}>
        {byLevel.map(
          (value, level) =>
            value > 0 && (
              <Typography
                key={RISKS[level].name}
                variant="body2"
                sx={{ color: RISKS[level].text, fontWeight: 600 }}
              >
                {RISKS[level].name} {miles(value)}
              </Typography>
            ),
        )}
      </Box>
    </ButtonBase>
  );
}
