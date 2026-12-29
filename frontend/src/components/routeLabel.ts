import { duration, miles } from '../lib/format';
import { RISKS } from '../lib/risk';
import type { TruckRoute } from '../lib/types';

export interface LabelState {
  selected: boolean;
  recommended: boolean;
}

/** The worst risk level on a route and how far it lasts, for example "High 50 mi". */
export function worstStretch({ worst, miles_by_risk }: TruckRoute): string {
  return `${RISKS[worst].name} ${miles(Object.values(miles_by_risk)[worst])}`;
}

/** A small summary of one route, placed on the map. */
export function routeLabel(route: TruckRoute, state: LabelState, onSelect: () => void) {
  const card = document.createElement('button');
  card.type = 'button';
  card.className = `route-label${state.selected ? ' selected' : ''}`;
  card.setAttribute('aria-pressed', String(state.selected));
  const add = (text: string, color = '') => {
    const row = document.createElement('span');
    row.textContent = text;
    row.style.color = color;
    card.append(row);
  };
  if (state.recommended) add('Recommended');
  add(`${duration(route.duration_s)}, ${miles(route.distance_mi)}`);
  add(worstStretch(route), RISKS[route.worst].text);
  card.addEventListener('click', (event) => {
    event.stopPropagation(); // the map would treat this as a click on the road below
    onSelect();
  });
  return card;
}
