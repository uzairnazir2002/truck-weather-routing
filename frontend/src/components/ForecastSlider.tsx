import PauseIcon from '@mui/icons-material/Pause';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import IconButton from '@mui/material/IconButton';
import Paper from '@mui/material/Paper';
import Slider from '@mui/material/Slider';
import Typography from '@mui/material/Typography';
import { useEffect, useRef, useState } from 'react';
import { localTime } from '../lib/format';
import { RISKS } from '../lib/risk';

export const FORECAST_HOURS = 48;
const HOURS_PER_SECOND = 4;
const MARKS = [0, 12, 24, 36, 48].map((value) => ({
  value,
  label: value ? `+${value} h` : 'Departure',
}));

interface Props {
  hour: number;
  departure: string;
  timeZone: string;
  loading: boolean;
  error: string | null;
  onChange: (hour: number) => void;
  onRetry: () => void;
}

export function ForecastSlider(props: Props) {
  const { hour, departure, timeZone, loading, error, onChange, onRetry } = props;
  const [playing, setPlaying] = useState(false);
  const current = useRef(hour);
  current.current = hour;
  const ready = !loading && !error;

  useEffect(() => {
    if (!playing || !ready) return;
    let frame = 0;
    let last = performance.now();
    const tick = (now: number) => {
      // The first frame can carry a time slightly before `last`.
      const next = current.current + (Math.max(now - last, 0) / 1000) * HOURS_PER_SECOND;
      last = now;
      onChange(Math.min(next, FORECAST_HOURS));
      if (next >= FORECAST_HOURS) setPlaying(false);
      else frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, ready, onChange]);

  function toggle() {
    if (!playing && hour >= FORECAST_HOURS) onChange(0);
    setPlaying(!playing);
  }

  const time = localTime(new Date(departure).getTime() + hour * 3_600_000, timeZone);

  return (
    <Paper elevation={3} sx={{ p: 1.5, borderRadius: 1.5 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, minHeight: 40 }}>
        <IconButton
          onClick={toggle}
          disabled={!ready}
          aria-label={playing ? 'Pause the forecast' : 'Play the forecast'}
        >
          {playing ? <PauseIcon /> : <PlayArrowIcon />}
        </IconButton>
        <Typography component="h2" variant="h2" sx={{ fontVariantNumeric: 'tabular-nums' }}>
          {time}
        </Typography>
        {loading && (
          <Typography variant="body2" color="text.secondary" role="status">
            <CircularProgress size={12} sx={{ mr: 0.75 }} />
            Loading heatmap
          </Typography>
        )}
        {error && (
          <Typography variant="body2" color="error" role="alert">
            {error}{' '}
            <Button size="small" onClick={onRetry}>
              Load heatmap again
            </Button>
          </Typography>
        )}
      </Box>
      <Box sx={{ px: 3.5 }}>
        <Slider
          value={hour}
          min={0}
          max={FORECAST_HOURS}
          step={0.25}
          marks={MARKS}
          disabled={!ready}
          aria-label="Forecast hours after departure"
          getAriaValueText={() => time}
          onChange={(_, value) => {
            setPlaying(false);
            onChange(value as number);
          }}
          sx={{
            '& .MuiSlider-markLabel': { fontSize: '0.78rem' },
            // A new value every frame keeps restarting the default transition, which holds the thumb still.
            ...(playing && { '& .MuiSlider-thumb, & .MuiSlider-track': { transition: 'none' } }),
          }}
        />
      </Box>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1.5, px: 1 }}>
        {RISKS.map(({ name, color }) => (
          <Typography
            key={name}
            variant="body2"
            sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}
          >
            <Box
              component="span"
              sx={{ width: 12, height: 12, borderRadius: 0.5, bgcolor: color }}
            />
            {name}
          </Typography>
        ))}
        <Typography variant="body2" sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
          <Box
            component="span"
            sx={{ width: 12, height: 12, borderRadius: '50%', bgcolor: '#1d6fe0' }}
          />
          Truck at this time
        </Typography>
      </Box>
    </Paper>
  );
}
