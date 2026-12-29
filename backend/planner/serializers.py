from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone
from rest_framework import serializers

from .services.geo import distance
from .services.planning import Trip
from .services.weather import timezone_at

MAX_LOAD_LB = 48_000
MAX_DAYS_AHEAD = 10


class PlaceSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=24, max_value=50)
    lon = serializers.FloatField(min_value=-125, max_value=-66)


class TripSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    # Wall-clock time at the origin, for example 2027-01-02T08:00.
    departure = serializers.RegexField(r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")
    load_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)
    interval_mi = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate(self, data):
        origin = (data["origin"]["lat"], data["origin"]["lon"])
        destination = (data["destination"]["lat"], data["destination"]["lon"])
        if distance(origin, destination) < 5:
            raise serializers.ValidationError("Choose places at least 5 miles apart.")

        try:
            local = datetime.fromisoformat(data["departure"])
        except ValueError:
            raise serializers.ValidationError({"departure": "Enter a real date."}) from None
        departure = local.replace(tzinfo=ZoneInfo(timezone_at(origin)))
        now = timezone.now()
        if departure < now - timedelta(hours=1):
            raise serializers.ValidationError({"departure": "Departure is in the past."})
        if departure > now + timedelta(days=MAX_DAYS_AHEAD):
            raise serializers.ValidationError(
                {"departure": f"Choose a departure within {MAX_DAYS_AHEAD} days."}
            )
        return Trip(origin, destination, departure, data["load_lb"], data["interval_mi"])
