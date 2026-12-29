import SwapVertIcon from '@mui/icons-material/SwapVert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import FormLabel from '@mui/material/FormLabel';
import IconButton from '@mui/material/IconButton';
import InputAdornment from '@mui/material/InputAdornment';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Tooltip from '@mui/material/Tooltip';
import { memo, useEffect, useState, type FormEvent } from 'react';
import { fetchTimezone } from '../lib/api';
import { wallClockNow } from '../lib/format';
import type { Place, TripRequest } from '../lib/types';
import { PlaceField } from './PlaceField';

const MAX_LOAD_LB = 48_000;
const INTERVALS = [10, 25, 50];

interface Props {
  busy: boolean;
  onSubmit: (trip: TripRequest) => void;
}

function loadHint(load: number): string {
  if (load > 40_000) return 'Over 40,000 lb: wind from 35 mph is Severe, from 45 mph No Travel';
  if (load > 30_000) return 'Over 30,000 lb: wind from 45 mph is No Travel';
  return 'Standard wind limits apply';
}

export const TripForm = memo(function TripForm({ busy, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [zone, setZone] = useState<string>();
  const [departure, setDeparture] = useState(() => wallClockNow(undefined));
  const [departureEdited, setDepartureEdited] = useState(false);
  const [load, setLoad] = useState('35000');
  const [interval, setInterval] = useState(25);

  useEffect(() => {
    setZone(undefined);
    if (!origin) return;
    const controller = new AbortController();
    // Without a time zone the form still works: the server reads the time as local to the origin.
    fetchTimezone(origin, controller.signal)
      .then(({ timezone }) => setZone(timezone))
      .catch(() => undefined);
    return () => controller.abort();
  }, [origin]);

  useEffect(() => {
    if (zone && !departureEdited) setDeparture(wallClockNow(zone));
  }, [zone, departureEdited]);

  const loadLb = Number(load);
  const loadIsValid = load.trim() !== '' && loadLb >= 0 && loadLb <= MAX_LOAD_LB;
  const ready = origin && destination && departure && loadIsValid;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready) return;
    onSubmit({ origin, destination, departure, load_lb: loadLb, interval_mi: interval });
  }

  function swap() {
    setOrigin(destination);
    setDestination(origin);
  }

  return (
    <Stack component="form" spacing={2} onSubmit={submit}>
      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr auto', gap: 1, alignItems: 'center' }}>
        <Stack spacing={1.5}>
          <PlaceField label="Origin" value={origin} onChange={setOrigin} />
          <PlaceField label="Destination" value={destination} onChange={setDestination} />
        </Stack>
        <Tooltip title="Swap origin and destination">
          <IconButton onClick={swap} aria-label="Swap origin and destination">
            <SwapVertIcon />
          </IconButton>
        </Tooltip>
      </Box>

      <TextField
        label="Departure"
        type="datetime-local"
        value={departure}
        onChange={(event) => {
          setDeparture(event.target.value);
          setDepartureEdited(true);
        }}
        helperText={
          zone
            ? `Local time at the origin (${zone.replaceAll('_', ' ')})`
            : 'Local time at the origin'
        }
        slotProps={{ inputLabel: { shrink: true } }}
      />

      <TextField
        label="Load weight"
        type="number"
        value={load}
        onChange={(event) => setLoad(event.target.value)}
        error={!loadIsValid}
        helperText={loadIsValid ? loadHint(loadLb) : 'Enter a load from 0 to 48,000 lb'}
        slotProps={{
          htmlInput: { min: 0, max: MAX_LOAD_LB, step: 500 },
          input: { endAdornment: <InputAdornment position="end">lb</InputAdornment> },
        }}
      />

      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 2 }}>
        <FormLabel id="interval-label" sx={{ fontSize: '0.9rem' }}>
          Check weather every
        </FormLabel>
        <ToggleButtonGroup
          exclusive
          size="small"
          color="primary"
          value={interval}
          aria-labelledby="interval-label"
          onChange={(_, value: number | null) => value && setInterval(value)}
        >
          {INTERVALS.map((value) => (
            <ToggleButton key={value} value={value} sx={{ px: 1.75 }}>
              {value} mi
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Box>

      <Button type="submit" variant="contained" size="large" disabled={!ready} loading={busy}>
        Compare routes
      </Button>
    </Stack>
  );
});
