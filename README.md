# Weather-Aware Truck Routing

A React and Django app that compares three truck routes and recommends the safest one, using the weather expected **when the truck reaches each point**, the load weight and the travel time.

**Live app:** https://truck-weather-routing-khaki.vercel.app

![A trip from Los Angeles to Las Vegas during a storm: three routes coloured by risk, the recommended one, and the heatmap](docs/screenshot.jpg)

## Run it

You need Python 3.12+ and Node 22+. No API keys or database are needed.

```bash
# API, on port 8000
cd backend
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt      # Windows: .venv\Scripts\pip
.venv/bin/python manage.py runserver

# App, in a second terminal, on port 5173
cd frontend
npm install
npm run dev
```

Or run everything on port 8000 with Docker:

```bash
docker build -t truck-routing .
docker run -p 8000:8000 truck-routing
```

Tests: `pytest` in `backend`, `npm test` in `frontend`. They do not use the network.

The live app runs on Vercel, which serves the React build and runs Django for `/api` (see `vercel.json`). Every push to `main` updates it.

## How it works

1. **Routes.** Valhalla's truck profile plans the trip using the vehicle's weight (a 35,000 lb empty truck plus the load). If it returns fewer than three routes, the app looks for more by driving through points on either side of the main route, first near its middle and then nearer its ends. A detour is dropped if it shares over 80% of its path with another route, takes over 1.6 times as long, or doubles back.
2. **Checkpoints.** Every 10, 25 or 50 miles, plus the destination. ETAs follow the driving time of each road section, not one average speed.
3. **Weather.** Open-Meteo's hourly forecast at each checkpoint's ETA. Wind is interpolated between hours. Rain and snow are totals for the hour that contains the ETA.
4. **Risk.** The worst of wind, rain and snow, including the load rules.
5. **Recommendation.** Fewest Severe miles, then fewest High miles, then lowest average risk, then shortest time. The app says which rule decided it.
6. **Map.** Every route is coloured by risk and has its checkpoints and a short summary beside it. The selected route also shows arrival times. Zoom in to see more of them, or select a checkpoint for its weather.
7. **Heatmap.** Up to 130 forecast points around the routes, for 49 hours. Points close to a checkpoint reuse its forecast, because the free weather service limits lookups per minute. The browser works out once how each point affects each pixel, so moving the slider only mixes numbers.

| Where | What |
|---|---|
| `backend/planner/services/risk.py` | Risk and load rules |
| `backend/planner/services/planning.py` | Checkpoints, ETAs, ranking |
| `backend/planner/services/routing.py` | Finding three different routes |
| `backend/planner/services/weather.py` | Forecasts and caching |
| `backend/planner/services/corridor.py` | Heatmap grid |
| `frontend/src/lib/heatmap.ts` | Drawing the heatmap |
| `frontend/src/lib/labels.ts` | Placing route summaries so they do not overlap |

## Decisions where the brief left room

- **No Travel miles rank before Severe miles.** The brief's order starts at Severe, but a route this truck may not use should never win. If every route has No Travel miles, the app advises against leaving.
- **Average risk is compared to two decimals**, as shown in the app. Below that, the routes count as equally risky and the faster one wins.
- **Risk is rated on the values shown**, rounded as in the table, so 35.0 mph on screen is always High.
- **Wind means sustained wind.** Gusts are shown but do not change the risk.
- **Rain of exactly 1.00 in/hr and snow of exactly 3.0 in/hr are Severe**, because the table puts No Travel above those values.
- **Each checkpoint stands for the road halfway to its neighbours**, so the miles in each risk level add up to the route length.
- **Departure is local time at the origin**, wherever the user is.
- **A missing forecast is an error**, never treated as calm weather.

## Known limits

- ETAs do not include rest breaks or live traffic.
- Where few roads exist, there may be fewer than three sensible routes. The app says so instead of offering a poor one.
- Trips beyond the truck router's distance limit (about 930 miles in a straight line) use OSRM with car speeds. The app says so when this happens.
- Forecast points closer than about 7 miles share one lookup, which is near the resolution of the forecast itself. The heatmap uses a wider grid than the checkpoints, so the two can differ slightly.
- A coast-to-coast trip checked every 10 miles needs more forecasts than the free weather service allows per minute, so it can take about a minute. At 25 miles it takes a few seconds.
- The free public services limit how often they can be used. The app caches results and explains when a service is busy.

## Data

Routes: [Valhalla](https://github.com/valhalla/valhalla) (hosted by FOSSGIS) and [OSRM](https://project-osrm.org). Weather: [Open-Meteo](https://open-meteo.com). Place search: [Photon](https://photon.komoot.io). Map: [OpenFreeMap](https://openfreemap.org), with data from OpenStreetMap.
