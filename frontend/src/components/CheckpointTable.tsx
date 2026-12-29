import Box from '@mui/material/Box';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import { localTime } from '../lib/format';
import { risk } from '../lib/risk';
import type { Checkpoint } from '../lib/types';

interface Props {
  checkpoints: Checkpoint[];
  active: number | null;
  onSelect: (index: number) => void;
}

export function CheckpointTable({ checkpoints, active, onSelect }: Props) {
  return (
    <Table
      size="small"
      sx={{
        '& th, & td': { px: 0.75, fontVariantNumeric: 'tabular-nums' },
        '& th': { fontWeight: 600 },
      }}
    >
      <TableHead>
        <TableRow>
          <TableCell>Mile</TableCell>
          <TableCell>ETA</TableCell>
          <TableCell align="right">Wind</TableCell>
          <TableCell align="right">Rain</TableCell>
          <TableCell align="right">Snow</TableCell>
          <TableCell>Risk</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {checkpoints.map((c, index) => (
          <TableRow
            key={c.mile}
            hover
            selected={index === active}
            tabIndex={0}
            onClick={() => onSelect(index)}
            onKeyDown={(event) => event.key === 'Enter' && onSelect(index)}
            sx={{ cursor: 'pointer' }}
          >
            <TableCell>{Math.round(c.mile)}</TableCell>
            <TableCell sx={{ whiteSpace: 'nowrap' }}>
              {localTime(c.eta, c.timezone, false)}
            </TableCell>
            <TableCell align="right">{c.wind_mph.toFixed(1)}</TableCell>
            <TableCell align="right">{c.rain_in_hr.toFixed(3)}</TableCell>
            <TableCell align="right">{c.snow_in_hr.toFixed(2)}</TableCell>
            <TableCell sx={{ whiteSpace: 'nowrap', color: risk(c.risk).text, fontWeight: 600 }}>
              <Box
                component="span"
                sx={{
                  display: 'inline-block',
                  width: 9,
                  height: 9,
                  mr: 0.75,
                  borderRadius: '50%',
                  bgcolor: risk(c.risk).color,
                }}
              />
              {risk(c.risk).name}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
