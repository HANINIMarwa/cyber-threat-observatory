from taxonomy import ThreatCategory, ThreatVector, category_for, classify_vector


def test_ransomware_keyword():
    assert classify_vector("LockBit ransom note") == ThreatVector.RANSOMWARE


def test_first_match_wins():
    # "ransom" est déclaré avant "trojan" dans VECTOR_KEYWORDS
    assert classify_vector("trojan", "ransomware") == ThreatVector.RANSOMWARE


def test_case_insensitive_and_multiple_texts():
    assert classify_vector(None, "", "PHISHING kit") == ThreatVector.PHISHING


def test_unknown_text_is_other():
    assert classify_vector("nothing relevant here") == ThreatVector.OTHER
    assert category_for(ThreatVector.OTHER) == ThreatCategory.INCONNU


def test_categories_follow_guide():
    assert category_for(ThreatVector.MALWARE) == ThreatCategory.CUPIDE
    assert category_for(ThreatVector.PHISHING) == ThreatCategory.CUPIDE
    assert category_for(ThreatVector.VULNERABILITY) == ThreatCategory.STRATEGIQUE
    assert category_for(ThreatVector.SUPPLY_CHAIN) == ThreatCategory.STRATEGIQUE
