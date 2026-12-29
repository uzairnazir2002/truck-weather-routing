import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { useEffect, useState } from 'react';

const SLOW_AFTER_MS = 12_000;

export function PlanLoading() {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <Stack spacing={1.5} role="status">
      <Typography color="text.secondary">
        {slow
          ? 'Still working. The free weather service can be busy, so this may take up to a minute.'
          : 'Finding three routes and checking the weather'}
      </Typography>
      {[0, 1, 2].map((i) => (
        <Skeleton key={i} variant="rounded" height={128} />
      ))}
    </Stack>
  );
}
