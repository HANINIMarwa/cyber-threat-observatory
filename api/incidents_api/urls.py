from django.urls import path
from . import views

urlpatterns = [
    path("summary/",            views.summary,           name="summary"),
    path("incidents/",          views.IncidentList.as_view(), name="incident-list"),
    path("stats/by_vector/",    views.stats_by_vector,   name="stats-vector"),
    path("stats/by_category/",  views.stats_by_category, name="stats-category"),
    path("stats/daily/",        views.stats_daily,       name="stats-daily"),
    path("stats/severity/",     views.stats_severity,    name="stats-severity"),
    path("stats/weekly/",       views.stats_weekly,      name="stats-weekly"),
    path("predict/",            views.predict_vector,    name="predict"),
    # --- Exports (Jalon suivant : boutons Télécharger CSV / PDF) ---
    path("export/csv/",         views.export_csv,        name="export-csv"),
    path("export/pdf/",         views.export_pdf,        name="export-pdf"),
]
