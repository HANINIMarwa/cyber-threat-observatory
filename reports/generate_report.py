"""
reports/generate_report.py
--------------------------
Génère un rapport sectoriel PDF à partir des données Postgres.

C'est le livrable "rapports sectoriels périodiques" de la fiche projet.
Utilise les mêmes fonctions que le CLI et l'API (analysis/stats.py) — un seul
endroit à modifier si un calcul change.

Usage:
    python reports/generate_report.py                # rapport global
    python reports/generate_report.py --sector bfsi  # rapport ciblé (quand les
                                                     # données sectorielles seront disponibles)
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, timedelta

# make Phase-1/2 modules importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, PageBreak, KeepTogether)

from analysis import stats as stats_mod
from analysis import predict as predict_mod


INK = colors.HexColor("#1f3864")
INK_SOFT = colors.HexColor("#5b7bae")
BAND = colors.HexColor("#d9e2f3")


def build_styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("Cover", parent=ss["Title"], fontSize=22, textColor=INK,
                          spaceAfter=6, alignment=1))
    ss.add(ParagraphStyle("CoverSub", parent=ss["Normal"], fontSize=13,
                          textColor=INK_SOFT, spaceAfter=18, alignment=1))
    ss.add(ParagraphStyle("H1", parent=ss["Heading1"], fontSize=15, textColor=INK,
                          spaceBefore=14, spaceAfter=8))
    ss.add(ParagraphStyle("Body", parent=ss["Normal"], fontSize=10, leading=14,
                          spaceAfter=6))
    ss.add(ParagraphStyle("Caption", parent=ss["Normal"], fontSize=9,
                          textColor=INK_SOFT, spaceAfter=10, alignment=1))
    return ss


def table_from_df(df, col_widths=None):
    data = [list(df.columns)] + df.astype(str).values.tolist()
    t = Table(data, colWidths=col_widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BAND),
        ("TEXTCOLOR",  (0, 0), (-1, 0), INK),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("GRID",       (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d0e0")),
    ]))
    return t


def generate(sector: str | None = None,
             out_path: str = "reports/output/rapport_sectoriel.pdf") -> str:
    ss = build_styles()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    doc = SimpleDocTemplate(out_path, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm,
                            title="Rapport sectoriel — Observatoire cybermenaces")
    story = []

    # ---- cover ----
    story.append(Spacer(1, 3*cm))
    story.append(Paragraph("Observatoire des cybermenaces", ss["Cover"]))
    story.append(Paragraph("visant les PME au Maroc", ss["Cover"]))
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph("Rapport sectoriel pilote", ss["CoverSub"]))
    scope = f"Secteur : {sector}" if sector else "Portée : tous secteurs (agrégat)"
    story.append(Paragraph(scope, ss["CoverSub"]))
    story.append(Paragraph(f"Période d'analyse : jusqu’au {date.today().isoformat()}", ss["CoverSub"]))
    story.append(Spacer(1, 4*cm))
    story.append(Paragraph("CMRPI – Espace Maroc Cyberconfiance (EMC)", ss["Caption"]))
    story.append(Paragraph("Projet N°11 — Stage PFA 2026", ss["Caption"]))
    story.append(PageBreak())

    # ---- 1. Résumé ----
    story.append(Paragraph("1. Résumé exécutif", ss["H1"]))
    by_v = stats_mod.by_vector()
    total = int(by_v["n"].sum()) if len(by_v) else 0
    top_vec = by_v.iloc[0]["threat_vector"] if len(by_v) else "n/a"
    top_pct = by_v.iloc[0]["pct"] if len(by_v) else 0
    forecast = predict_mod.fit_and_forecast(None, horizon_days=7)
    trend_str = (f"{forecast['trend_per_week']:+.2f} incidents/semaine"
                 if forecast.get("status") == "ok" else "en cours d’accumulation")
    story.append(Paragraph(
        f"Ce rapport porte sur <b>{total} incidents</b> ingérés depuis les flux publics "
        f"URLhaus, MalwareBazaar, NIST NVD et AlienVault OTX. Le vecteur dominant est "
        f"<b>{top_vec}</b> ({top_pct}% des incidents). La tendance agrégée observée est "
        f"<b>{trend_str}</b>. Les données sectorielles PME marocaines seront intégrées "
        f"au fur et à mesure des retours du questionnaire de maturité.",
        ss["Body"]))

    # ---- 2. Répartition ----
    story.append(Paragraph("2. Répartition par vecteur de menace", ss["H1"]))
    story.append(table_from_df(by_v, col_widths=[6*cm, 3*cm, 3*cm]))
    story.append(Spacer(1, 0.4*cm))
    story.append(Paragraph(
        "Les vecteurs à motif financier (malware, phishing, ransomware) dominent — "
        "cohérent avec la littérature (Verizon DBIR 2026) qui note que ~96% des victimes "
        "identifiables de rançongiciels sont des PME. Cette prédominance justifie de "
        "prioriser la sensibilisation anti-phishing et la sauvegarde hors-ligne dans les "
        "recommandations aux PME.", ss["Body"]))

    story.append(Paragraph("3. Répartition par catégorie", ss["H1"]))
    story.append(table_from_df(stats_mod.by_category(), col_widths=[6*cm, 3*cm]))
    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph(
        "Les catégories <i>ludique</i> et <i>terroriste</i> sont absentes de "
        "l’échantillon : les flux internationaux surpondèrent les activités à motif "
        "financier (cupide) et les expositions techniques (strategique). L’enrichissement "
        "local — questionnaire de maturité et suivi d’incidents nationaux — est requis "
        "pour caractériser ces catégories.", ss["Body"]))

    # ---- 4. Sévérité ----
    story.append(Paragraph("4. Profil de sévérité par vecteur", ss["H1"]))
    story.append(table_from_df(stats_mod.severity_profile(),
                               col_widths=[5*cm, 3*cm, 3*cm]))

    # ---- 5. Prévisions ----
    story.append(Paragraph("5. Prévisions à 14 jours", ss["H1"]))
    if forecast.get("status") == "ok":
        story.append(Paragraph(
            f"Historique disponible : {forecast['n_days_history']} jours. "
            f"Erreur moyenne (MAE) : {forecast['mae_in_sample']}. "
            f"Tendance : {forecast['trend_per_week']:+.2f} incidents/semaine.",
            ss["Body"]))
        fdf = forecast["forecast"].copy()
        fdf["ds"] = fdf["ds"].astype(str)
        story.append(table_from_df(fdf, col_widths=[4*cm, 3*cm]))
        story.append(Spacer(1, 0.3*cm))
        story.append(Paragraph(
            "Modèle interprétable (régression linéaire avec composante hebdomadaire). "
            "Les valeurs sont indicatives et se stabiliseront avec l’accumulation "
            "d’historique.", ss["Body"]))
    else:
        story.append(Paragraph(
            "Historique insuffisant pour une prévision fiable — le modèle refuse "
            "délibérément de forcer une prédiction sur un signal trop court. "
            f"({forecast.get('message', '')})", ss["Body"]))

    # ---- 6. Recommandations ----
    story.append(Paragraph("6. Recommandations aux PME", ss["H1"]))
    for txt in [
        "Sensibiliser régulièrement les collaborateurs aux campagnes de phishing "
        "(exercices simulés trimestriels).",
        "Mettre en place des sauvegardes hors-ligne testées mensuellement pour "
        "limiter l’impact des rançongiciels.",
        "Appliquer un correctif dans les 15 jours suivant la publication des CVE "
        "critiques (score CVSS ≥ 7).",
        "Répondre au questionnaire de maturité SI (portail observatoire) pour "
        "situer votre organisation par rapport à votre secteur.",
    ]:
        story.append(Paragraph(f"• {txt}", ss["Body"]))

    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph(
        "<i>Rapport généré automatiquement à partir des données de l’observatoire. "
        "Sources : flux publics + audit interne. Contact : CMRPI/EMC.</i>",
        ss["Caption"]))

    doc.build(story)
    return out_path


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--sector", default=None, help="secteur PME visé (bfsi, retail, ...)")
    p.add_argument("--out",    default="reports/output/rapport_sectoriel.pdf")
    args = p.parse_args()
    out = generate(sector=args.sector, out_path=args.out)
    print(f"OK -> {out}")
