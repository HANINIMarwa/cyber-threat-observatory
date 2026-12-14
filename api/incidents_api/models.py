"""
Django models — UNMANAGED. The tables are owned by sql/schema.sql (created by
Postgres on first start) and populated by the Airflow ETL. Django only reads.

We keep this file explicit so DRF serializers, admin (if added later), and
migrations tooling all see the schema. `managed = False` prevents Django from
trying to create/alter the table.
"""

from django.db import models


class Incident(models.Model):
    id = models.UUIDField(primary_key=True)
    source = models.TextField()
    date_observed = models.DateField()
    threat_category = models.TextField()
    threat_vector = models.TextField()
    sector = models.TextField(default="unknown")
    region = models.TextField(null=True, blank=True)
    severity = models.SmallIntegerField(default=0)
    risk_origin = models.TextField(default="externe")
    indicator = models.TextField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    raw_payload = models.JSONField(null=True, blank=True)
    ingested_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "incidents"
        ordering = ["-date_observed"]

    def __str__(self) -> str:
        return f"{self.source}/{self.threat_vector} @ {self.date_observed}"
