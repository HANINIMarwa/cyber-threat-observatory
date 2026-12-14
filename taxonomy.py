"""
taxonomy.py
-----------
Central taxonomy for the Observatoire des cybermenaces (CMRPI/EMC – Projet N°11).

Derived from the CMRPI/AUSIM guide (Sections 1, 3 and glossary). This module is the
single source of truth for how raw feed data gets classified. Everything downstream
(normalisation, storage, dashboards, reports) references these enums so the taxonomy
can change in exactly one place.
"""

from enum import Enum


# --------------------------------------------------------------------------- #
# 1. Top-level threat categories (Guide, Section 1)
# --------------------------------------------------------------------------- #
class ThreatCategory(str, Enum):
    LUDIQUE = "ludique"          # opportunistic / low-motive
    CUPIDE = "cupide"            # financially motivated (fraud, ransomware, extortion)
    TERRORISTE = "terroriste"    # ideologically motivated disruption
    STRATEGIQUE = "strategique"  # espionage / competitive / state-linked
    INCONNU = "inconnu"          # not yet classified


# --------------------------------------------------------------------------- #
# 2. Operational threat vectors (Guide, Section 3 + glossary)
# --------------------------------------------------------------------------- #
class ThreatVector(str, Enum):
    PHISHING = "phishing"
    RANSOMWARE = "ransomware"
    MALWARE = "malware"
    SPOOFING = "spoofing"
    CREDENTIAL_STUFFING = "credential_stuffing"
    DATA_EXFILTRATION = "data_exfiltration"
    SOCIAL_ENGINEERING = "social_engineering"
    MOBILE_RISK = "mobile_risk"
    EMAIL_THREAT = "email_threat"
    SUPPLY_CHAIN = "supply_chain"
    VULNERABILITY = "vulnerability"   # CVE-style software flaw
    OTHER = "other"


class RiskOrigin(str, Enum):
    EXTERNE = "externe"
    INTERNE = "interne"
    INCONNU = "inconnu"


# --------------------------------------------------------------------------- #
# 3. Moroccan SME sector list (design work — the guide does not provide this)
#    Aligns with CGEM / HCP sector groupings, kept intentionally short.
# --------------------------------------------------------------------------- #
class Sector(str, Enum):
    BFSI = "bfsi"                     # banking, finance, insurance
    RETAIL = "retail"
    MANUFACTURING = "manufacturing"
    PUBLIC_ADMIN = "public_admin"
    TOURISM = "tourism"
    HEALTHCARE = "healthcare"
    EDUCATION = "education"
    TELECOM_IT = "telecom_it"
    AGRICULTURE = "agriculture"
    TRANSPORT_LOGISTICS = "transport_logistics"
    OTHER = "other"
    UNKNOWN = "unknown"


# --------------------------------------------------------------------------- #
# 4. Auto-tagging rules
#    Feeds rarely use the guide's vocabulary, so we map their raw tags/keywords
#    onto our taxonomy. Order matters: first match wins in classify_vector().
# --------------------------------------------------------------------------- #

# keyword (lowercase substring) -> ThreatVector
VECTOR_KEYWORDS: dict[str, ThreatVector] = {
    "ransom": ThreatVector.RANSOMWARE,
    "locker": ThreatVector.RANSOMWARE,
    "phish": ThreatVector.PHISHING,
    "credential": ThreatVector.CREDENTIAL_STUFFING,
    "stuffing": ThreatVector.CREDENTIAL_STUFFING,
    "spoof": ThreatVector.SPOOFING,
    "exfil": ThreatVector.DATA_EXFILTRATION,
    "leak": ThreatVector.DATA_EXFILTRATION,
    "social": ThreatVector.SOCIAL_ENGINEERING,
    "keylog": ThreatVector.SOCIAL_ENGINEERING,
    "android": ThreatVector.MOBILE_RISK,
    "mobile": ThreatVector.MOBILE_RISK,
    "smish": ThreatVector.MOBILE_RISK,
    "email": ThreatVector.EMAIL_THREAT,
    "spam": ThreatVector.EMAIL_THREAT,
    "supply": ThreatVector.SUPPLY_CHAIN,
    "trojan": ThreatVector.MALWARE,
    "botnet": ThreatVector.MALWARE,
    "loader": ThreatVector.MALWARE,
    "stealer": ThreatVector.MALWARE,
    "rat": ThreatVector.MALWARE,
    "worm": ThreatVector.MALWARE,
    "backdoor": ThreatVector.MALWARE,
    "exploit": ThreatVector.VULNERABILITY,
    "cve": ThreatVector.VULNERABILITY,
    "vuln": ThreatVector.VULNERABILITY,
    "malware": ThreatVector.MALWARE,
}

# ThreatVector -> default ThreatCategory (best-effort; can be overridden per source)
VECTOR_TO_CATEGORY: dict[ThreatVector, ThreatCategory] = {
    ThreatVector.RANSOMWARE: ThreatCategory.CUPIDE,
    ThreatVector.PHISHING: ThreatCategory.CUPIDE,
    ThreatVector.CREDENTIAL_STUFFING: ThreatCategory.CUPIDE,
    ThreatVector.DATA_EXFILTRATION: ThreatCategory.CUPIDE,
    ThreatVector.SPOOFING: ThreatCategory.CUPIDE,
    ThreatVector.SOCIAL_ENGINEERING: ThreatCategory.CUPIDE,
    ThreatVector.EMAIL_THREAT: ThreatCategory.CUPIDE,
    ThreatVector.MALWARE: ThreatCategory.CUPIDE,
    ThreatVector.MOBILE_RISK: ThreatCategory.CUPIDE,
    ThreatVector.SUPPLY_CHAIN: ThreatCategory.STRATEGIQUE,
    ThreatVector.VULNERABILITY: ThreatCategory.STRATEGIQUE,
    ThreatVector.OTHER: ThreatCategory.INCONNU,
}


def classify_vector(*texts: str) -> ThreatVector:
    """Return the first ThreatVector whose keyword appears in any of the texts."""
    haystack = " ".join(t for t in texts if t).lower()
    for keyword, vector in VECTOR_KEYWORDS.items():
        if keyword in haystack:
            return vector
    return ThreatVector.OTHER


def category_for(vector: ThreatVector) -> ThreatCategory:
    """Best-effort category for a given vector."""
    return VECTOR_TO_CATEGORY.get(vector, ThreatCategory.INCONNU)
