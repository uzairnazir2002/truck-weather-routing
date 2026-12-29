from django.http import JsonResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import PlaceSerializer, TripSerializer
from .services import corridor, places, planning, weather
from .services.errors import PlannerError


class PlannerView(APIView):
    throttle_scope = "plan"

    def handle_exception(self, exc):
        if isinstance(exc, PlannerError):
            return Response({"detail": str(exc)}, status=exc.status)
        return super().handle_exception(exc)

    @staticmethod
    def trip(request):
        serializer = TripSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class PlanView(PlannerView):
    def post(self, request):
        return Response(planning.plan(self.trip(request)))


class CorridorView(PlannerView):
    def post(self, request):
        return Response(corridor.corridor(self.trip(request)))


class PlaceSearchView(PlannerView):
    throttle_scope = "geocode"

    def get(self, request):
        query = request.query_params.get("q", "").strip()[:100]
        return Response(places.search(query) if len(query) >= 3 else [])


class TimezoneView(PlannerView):
    throttle_scope = "geocode"

    def get(self, request):
        serializer = PlaceSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        place = serializer.validated_data
        return Response({"timezone": weather.timezone_at((place["lat"], place["lon"]))})


def not_found(request, exception):
    """Unknown addresses answer in JSON, like the rest of the API."""
    return JsonResponse({"detail": "Not found."}, status=404)
