from rest_framework import serializers
from .models import Incident


class IncidentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Incident
        fields = ["id", "source", "date_observed", "threat_category", "threat_vector",
                  "sector", "region", "severity", "risk_origin", "indicator",
                  "description", "ingested_at"]
