import Box from '@mui/material/Box';
import type { Feature, FeatureCollection } from 'geojson';
import * as maplibregl from 'maplibre-gl';
import type { CanvasSource, GeoJSONSource, Map } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { memo, useEffect, useMemo, useRef, useState } from 'react';
import { localTime } from '../lib/format';
import { HeatmapPainter } from '../lib/heatmap';
import { positionAt, riskSegments } from '../lib/path';
import { RISKS, risk } from '../lib/risk';
import type { Checkpoint, Corridor, Plan } from '../lib/types';

maplibregl.setWorkerUrl(workerUrl);

const STYLE = 'https://tiles.openfreemap.org/styles/positron';
const USA: [[number, number], [number, number]] = [
  [-125, 24.5],
  [-66.5, 49.5],
];

interface Props {
  plan: Plan | null;
  corridor: Corridor | null;
  selectedId: number | null;
  checkpoint: number | null;
  hour: number;
  onSelectRoute: (id: number) => void;
  onSelectCheckpoint: (index: number | null) => void;
}

const collection = (features: Feature[] = []): FeatureCollection => ({
  type: 'FeatureCollection',
  features,
});

const line = (coordinates: number[][], properties = {}): Feature => ({
  type: 'Feature',
  properties,
  geometry: { type: 'LineString', coordinates },
});

const dot = (coordinates: number[], properties = {}): Feature => ({
  type: 'Feature',
  properties,
  geometry: { type: 'Point', coordinates },
});

function setData(map: Map, source: string, features: Feature[]) {
  (map.getSource(source) as GeoJSONSource).setData(collection(features));
}

function addLayers(map: Map) {
  for (const id of ['routes', 'segments', 'checkpoints', 'trucks', 'ends']) {
    map.addSource(id, { type: 'geojson', data: collection() });
  }
  const round = { 'line-cap': 'round', 'line-join': 'round' } as const;
  map.addLayer({
    id: 'routes',
    type: 'line',
    source: 'routes',
    layout: round,
    paint: { 'line-color': '#6d7f85', 'line-width': 4 },
  });
  // A wide invisible line makes the other routes easy to click.
  map.addLayer({
    id: 'routes-hit',
    type: 'line',
    source: 'routes',
    paint: { 'line-width': 18, 'line-opacity': 0 },
  });
  map.addLayer({
    id: 'segments-edge',
    type: 'line',
    source: 'segments',
    layout: round,
    paint: { 'line-color': '#14323a', 'line-width': 9 },
  });
  map.addLayer({
    id: 'segments',
    type: 'line',
    source: 'segments',
    layout: round,
    paint: { 'line-color': ['get', 'color'], 'line-width': 5.5 },
  });
  map.addLayer({
    id: 'checkpoints',
    type: 'circle',
    source: 'checkpoints',
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 3, 7, 6],
      'circle-color': ['get', 'color'],
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 4, 1, 7, 2],
    },
  });
  map.addLayer({
    id: 'ends',
    type: 'circle',
    source: 'ends',
    paint: {
      'circle-radius': 7,
      'circle-color': ['get', 'color'],
      'circle-stroke-color': '#14323a',
      'circle-stroke-width': 3,
    },
  });
  map.addLayer({
    id: 'trucks',
    type: 'circle',
    source: 'trucks',
    paint: {
      'circle-radius': 8,
      'circle-color': '#1d6fe0',
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 3,
    },
  });
}

function popupContent(c: Checkpoint): HTMLElement {
  const root = document.createElement('div');
  const add = (text: string, style = '') => {
    const row = document.createElement('div');
    row.textContent = text;
    row.style.cssText = style;
    root.append(row);
  };
  const cause = c.cause ? ` because of ${c.cause}` : '';
  add(`${risk(c.risk).name} risk${cause}`, `font-weight:700;color:${risk(c.risk).text}`);
  add(`Mile ${Math.round(c.mile)}, ${localTime(c.eta, c.timezone)}`);
  add(`Wind ${c.wind_mph.toFixed(1)} mph, gusts ${Math.round(c.gust_mph)} mph`);
  add(`Rain ${c.rain_in_hr.toFixed(3)} in/hr, snow ${c.snow_in_hr.toFixed(2)} in/hr`);
  return root;
}

export default memo(function RouteMap(props: Props) {
  const { plan, corridor, selectedId, checkpoint, hour, onSelectRoute, onSelectCheckpoint } = props;
  const container = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<Map | null>(null);
  const painter = useMemo(() => (corridor ? new HeatmapPainter(corridor) : null), [corridor]);
  const selected = plan?.routes.find((r) => r.id === selectedId) ?? null;

  useEffect(() => {
    const instance = new maplibregl.Map({
      container: container.current!,
      style: STYLE,
      bounds: USA,
      fitBoundsOptions: { padding: 24 },
      dragRotate: false,
      attributionControl: {
        compact: true,
        customAttribution:
          '<a href="https://open-meteo.com/" target="_blank" rel="noopener">Weather by Open-Meteo</a>',
      },
    });
    instance.touchZoomRotate.disableRotation();
    instance.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    instance.once('load', () => {
      addLayers(instance);
      setMap(instance);
    });
    return () => {
      setMap(null);
      instance.remove();
    };
  }, []);

  useEffect(() => {
    if (!map) return;
    const pickRoute = (event: maplibregl.MapLayerMouseEvent) =>
      onSelectRoute(event.features![0].properties.id);
    const pickCheckpoint = (event: maplibregl.MapLayerMouseEvent) =>
      onSelectCheckpoint(event.features![0].properties.index);
    const pointer = () => (map.getCanvas().style.cursor = 'pointer');
    const normal = () => (map.getCanvas().style.cursor = '');
    map.on('click', 'routes-hit', pickRoute);
    map.on('click', 'checkpoints', pickCheckpoint);
    for (const layer of ['routes-hit', 'checkpoints']) {
      map.on('mouseenter', layer, pointer);
      map.on('mouseleave', layer, normal);
    }
    return () => {
      map.off('click', 'routes-hit', pickRoute);
      map.off('click', 'checkpoints', pickCheckpoint);
      for (const layer of ['routes-hit', 'checkpoints']) {
        map.off('mouseenter', layer, pointer);
        map.off('mouseleave', layer, normal);
      }
    };
  }, [map, onSelectRoute, onSelectCheckpoint]);

  // Zoom to a new plan once, not every time another route is chosen.
  useEffect(() => {
    if (!map || !plan) return;
    const bounds = new maplibregl.LngLatBounds();
    plan.routes.forEach((r) => r.path.forEach((p) => bounds.extend(p)));
    map.fitBounds(bounds, {
      padding: { top: 48, left: 48, right: 48, bottom: 170 },
      duration: 900,
    });
  }, [map, plan]);

  useEffect(() => {
    if (!map) return;
    const others = plan?.routes.filter((r) => r !== selected) ?? [];
    setData(
      map,
      'routes',
      others.map((r) => line(r.path, { id: r.id })),
    );
    setData(
      map,
      'segments',
      selected
        ? riskSegments(selected).map((s) => line(s.line, { color: RISKS[s.risk].color }))
        : [],
    );
    setData(
      map,
      'checkpoints',
      selected?.checkpoints.map((c, index) =>
        dot([c.lon, c.lat], { index, color: risk(c.risk).color }),
      ) ?? [],
    );
    const path = selected?.path;
    setData(
      map,
      'ends',
      path
        ? [dot(path[0], { color: '#ffffff' }), dot(path[path.length - 1], { color: '#14323a' })]
        : [],
    );
  }, [map, plan, selected]);

  useEffect(() => {
    if (!map || !painter) return;
    painter.draw(0);
    map.addSource('heat', {
      type: 'canvas',
      canvas: painter.canvas,
      coordinates: painter.corners,
      animate: false,
    });
    // Under the first text layer, so place names stay readable.
    const labels = map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id;
    map.addLayer(
      { id: 'heat', type: 'raster', source: 'heat', paint: { 'raster-fade-duration': 0 } },
      labels,
    );
    return () => {
      if (!map.style) return; // the map itself was removed first
      map.removeLayer('heat');
      map.removeSource('heat');
    };
  }, [map, painter]);

  useEffect(() => {
    if (!map || !painter) return;
    painter.draw(hour);
    const source = map.getSource('heat') as CanvasSource | undefined;
    // Uploads the new picture once, instead of redrawing the map all the time.
    source?.play();
    source?.pause();
    map.triggerRepaint();
  }, [map, painter, hour]);

  useEffect(() => {
    if (!map) return;
    const seconds = hour * 3600;
    const truck = selected && dot(positionAt(selected.path, selected.path_seconds, seconds));
    setData(map, 'trucks', truck ? [truck] : []);
  }, [map, selected, hour]);

  useEffect(() => {
    const current = checkpoint === null ? undefined : selected?.checkpoints[checkpoint];
    if (!map || !current) return;
    const popup = new maplibregl.Popup({ offset: 12, maxWidth: '280px', focusAfterOpen: false })
      .setLngLat([current.lon, current.lat])
      .setDOMContent(popupContent(current))
      .addTo(map);
    popup.on('close', () => onSelectCheckpoint(null));
    if (!map.getBounds().contains([current.lon, current.lat])) {
      map.easeTo({ center: [current.lon, current.lat] });
    }
    return () => {
      popup.remove();
    };
  }, [map, selected, checkpoint, onSelectCheckpoint]);

  return (
    <Box
      ref={container}
      role="region"
      aria-label="Map of routes and weather risk"
      sx={{
        position: 'absolute',
        inset: 0,
        '& .maplibregl-popup-content': { font: 'inherit', fontSize: 14 },
      }}
    />
  );
});
