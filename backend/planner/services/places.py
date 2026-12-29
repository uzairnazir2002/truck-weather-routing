"""Place search with Photon, which (unlike Nominatim) allows search-as-you-type."""

from django.core.cache import cache

from .http import request_json

URL = "https://photon.komoot.io/api/"
# Mainland United States, where the trucks in this app drive.
US_BOUNDS = "-125,24.4,-66.9,49.4"


def search(query: str) -> list[dict]:
    key = "place:" + query.lower().encode().hex()[:200]
    if (places := cache.get(key)) is not None:
        return places
    data = request_json(
        "place search",
        "GET",
        URL,
        timeout=10,
        params={"q": query, "limit": 8, "lang": "en", "bbox": US_BOUNDS},
    )
    places, seen = [], set()
    for feature in data.get("features", []):
        info = feature["properties"]
        if info.get("countrycode") != "US":
            continue
        street = " ".join(filter(None, [info.get("housenumber"), info.get("street")]))
        parts = [info.get("name") or street, street, info.get("city"), info.get("state")]
        label = ", ".join(dict.fromkeys(p for p in parts if p))
        if label and label not in seen:
            seen.add(label)
            lon, lat = feature["geometry"]["coordinates"]
            places.append({"label": label, "lat": round(lat, 5), "lon": round(lon, 5)})
    cache.set(key, places[:6], 24 * 3600)
    return places[:6]
