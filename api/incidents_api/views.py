"""
API endpoints — the contract between the pipeline and the dashboard.

Design decisions worth defending:
- The list endpoint (/api/incidents/) supports query-string filters and pagination,
  standard REST practice.
- Aggregation endpoints (/api/stats/*) reuse the SAME functions as the CLI in
  analysis/stats.py. No SQL duplication: change a metric in one place, the CLI,
  the dashboard, and the report all see it.
- /api/predict/ delegates to analysis/predict.py. When history is insufficient,
  the API returns 200 with {status: "insufficient_data"}, NOT a 500. The dashboard
  can then render a friendly "not enough data yet" card instead of an error.
- /api/export/csv/ and /api/export/pdf/ stream the file as a download so the
  browser triggers a "save as" dialog. Same filters as /api/incidents/ apply.
"""

from __future__ import annotations

import csv
import io
import os
import sys
from datetime import date

from django.http import HttpResponse, FileResponse
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters as drf_filters

from .models import Incident
from .serializers import IncidentSerializer

# Reuse the Phase-2 analysis layer directly
from analysis import stats as stats_mod
from analysis import predict as predict_mod


class IncidentList(generics.ListAPIView):
    queryset = Incident.objects.all()
    serializer_class = IncidentSerializer
    filter_backends = [DjangoFilterBackend, drf_filters.SearchFilter, drf_filters.OrderingFilter]
    filterset_fields = ["source", "threat_vector", "threat_category", "sector", "severity"]
    search_fields = ["description", "indicator"]
    ordering_fields = ["date_observed", "severity", "ingested_at"]


@api_view(["GET"])
def stats_by_vector(_request):
    df = stats_mod.by_vector()
    return Response(df.to_dict(orient="records"))


@api_view(["GET"])
def stats_by_category(_request):
    df = stats_mod.by_category()
    return Response(df.to_dict(orient="records"))


@api_view(["GET"])
def stats_daily(request):
    vector = request.query_params.get("vector")
    df = stats_mod.daily_counts(vector)
    df["ds"] = df["ds"].astype(str)
    return Response(df.to_dict(orient="records"))


@api_view(["GET"])
def stats_severity(_request):
    df = stats_mod.severity_profile()
    return Response(df.to_dict(orient="records"))


@api_view(["GET"])
def stats_weekly(_request):
    df = stats_mod.weekly_summary()
    df["week"] = df["week"].astype(str)
    return Response(df.to_dict(orient="records"))


@api_view(["GET"])
def predict_vector(request):
    """Trend forecast for one vector (or aggregate if none given).
    Always 200: returns status=ok with forecast, or status=insufficient_data."""
    vector = request.query_params.get("vector")
    horizon = int(request.query_params.get("horizon", 14))
    res = predict_mod.fit_and_forecast(vector, horizon_days=horizon)
    if res.get("status") == "ok":
        fdf = res["forecast"]
        fdf["ds"] = fdf["ds"].astype(str)
        res["forecast"] = fdf.to_dict(orient="records")
    return Response(res, status=status.HTTP_200_OK)


@api_view(["GET"])
def summary(_request):
    """One call that powers the dashboard's KPI strip."""
    by_v = stats_mod.by_vector()
    total = int(by_v["n"].sum()) if len(by_v) else 0
    top_vector = by_v.iloc[0]["threat_vector"] if len(by_v) else None
    top_share = float(by_v.iloc[0]["pct"]) if len(by_v) else 0.0
    forecast_all = predict_mod.fit_and_forecast(None, horizon_days=7)
    trend = forecast_all.get("trend_per_week") if forecast_all.get("status") == "ok" else None
    n_days = forecast_all.get("n_days_history", 0)
    return Response({
        "total_incidents": total,
        "top_vector": top_vector,
        "top_vector_share_pct": top_share,
        "trend_per_week": trend,
        "history_days": n_days,
    })


# ---------------------------------------------------------------------------
# Export endpoints
# ---------------------------------------------------------------------------

# Colonnes essentielles retenues pour l'export CSV — pas le raw_payload ni les
# champs internes (id, ingested_at). Objectif : un fichier lisible par un
# non-technicien dans Excel / LibreOffice sans post-traitement.
CSV_COLUMNS = ["date_observed", "source", "threat_vector", "severity", "indicator"]


def _apply_filters(queryset, request):
    """Apply the same query-string filters as /api/incidents/ so the export
    matches whatever the user is currently looking at in the dashboard."""
    for field in ("source", "threat_vector", "threat_category", "sector"):
        value = request.query_params.get(field)
        if value:
            queryset = queryset.filter(**{field: value})
    severity = request.query_params.get("severity")
    if severity:
        try:
            queryset = queryset.filter(severity=int(severity))
        except ValueError:
            pass
    return queryset


@api_view(["GET"])
def export_csv(request):
    """Stream a CSV of the (filtered) incidents. Essential columns only."""
    qs = _apply_filters(Incident.objects.all(), request).order_by("-date_observed")

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(CSV_COLUMNS)
    for inc in qs.iterator(chunk_size=1000):
        writer.writerow([
            inc.date_observed.isoformat() if inc.date_observed else "",
            inc.source or "",
            inc.threat_vector or "",
            inc.severity if inc.severity is not None else "",
            (inc.indicator or "")[:500],   # cap very long URLs
        ])

    filename = f"incidents_{date.today().isoformat()}.csv"
    response = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@api_view(["GET"])
def export_pdf(request):
    """Generate the sectoral PDF report on demand and stream it back.

    Uses the same generator as the CLI (reports/generate_report.py) so the
    downloadable file is byte-identical to what analysts produce manually.
    """
    # Locate the reports module — sits at PROJECT_ROOT/reports/generate_report.py
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    from reports.generate_report import generate

    sector = request.query_params.get("sector") or None
    out_dir = os.path.join(project_root, "reports", "output")
    os.makedirs(out_dir, exist_ok=True)

    stamp = date.today().isoformat()
    suffix = f"_{sector}" if sector else ""
    out_path = os.path.join(out_dir, f"rapport_sectoriel{suffix}_{stamp}.pdf")

    generate(sector=sector, out_path=out_path)

    filename = os.path.basename(out_path)
    response = FileResponse(open(out_path, "rb"), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
