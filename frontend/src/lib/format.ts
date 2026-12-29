export function duration(seconds: number): string {
  const minutes = Math.round(seconds / 60);
  const hours = Math.floor(minutes / 60);
  return hours ? `${hours} h ${minutes % 60} min` : `${minutes} min`;
}

export const miles = (value: number) =>
  `${value.toLocaleString('en-US', { maximumFractionDigits: value < 10 ? 1 : 0 })} mi`;

export function localTime(when: string | number, timeZone: string, showZone = true): string {
  return new Intl.DateTimeFormat('en-US', {
    timeZone,
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: showZone ? 'short' : undefined,
  }).format(new Date(when));
}

/** The time now in a zone, as a datetime-local value rounded up to the next quarter hour. */
export function wallClockNow(timeZone: string | undefined, now = Date.now()): string {
  const quarter = 15 * 60_000;
  const next = new Date(Math.ceil(now / quarter) * quarter);
  // The Swedish locale formats dates as "2027-01-02 08:00".
  return next
    .toLocaleString('sv-SE', { timeZone, dateStyle: 'short', timeStyle: 'short' })
    .replace(' ', 'T');
}
