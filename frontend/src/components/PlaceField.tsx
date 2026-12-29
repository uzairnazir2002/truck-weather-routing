import Autocomplete from '@mui/material/Autocomplete';
import TextField from '@mui/material/TextField';
import { useEffect, useState } from 'react';
import { searchPlaces } from '../lib/api';
import type { Place } from '../lib/types';

interface Props {
  label: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
}

export function PlaceField({ label, value, onChange }: Props) {
  const [text, setText] = useState('');
  const [options, setOptions] = useState<Place[]>([]);
  const [status, setStatus] = useState<'idle' | 'loading' | 'failed'>('idle');

  useEffect(() => {
    const query = text.trim();
    if (query.length < 3 || query === value?.label) {
      setOptions([]);
      setStatus('idle');
      return;
    }
    const controller = new AbortController();
    setStatus('loading');
    const timer = setTimeout(() => {
      searchPlaces(query, controller.signal)
        .then((places) => {
          setOptions(places);
          setStatus('idle');
        })
        .catch(() => {
          if (!controller.signal.aborted) setStatus('failed');
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text, value]);

  const hint =
    text.trim().length < 3
      ? 'Type a US city or address'
      : status === 'failed'
        ? 'Place search is not available. Try again.'
        : 'No places found';

  return (
    <Autocomplete
      value={value}
      inputValue={text}
      options={options}
      loading={status === 'loading'}
      noOptionsText={hint}
      filterOptions={(all) => all}
      getOptionLabel={(place) => place.label}
      isOptionEqualToValue={(a, b) => a.lat === b.lat && a.lon === b.lon}
      onChange={(_, place) => onChange(place)}
      onInputChange={(_, input) => setText(input)}
      renderInput={(params) => <TextField {...params} label={label} />}
    />
  );
}
