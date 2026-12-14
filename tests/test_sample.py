from collections import Counter

from load_sample import read_sample


def test_sample_dataset_is_consistent():
    incidents = read_sample()
    assert len(incidents) == 2660
    assert len({i.date_observed for i in incidents}) >= 14     # assez pour la prévision
    assert len({(i.source, i.indicator) for i in incidents}) == len(incidents)  # pas de doublon
    assert set(Counter(i.source for i in incidents)) == {"urlhaus", "malwarebazaar", "cve_nvd", "otx"}
    assert all(0 <= i.severity <= 4 for i in incidents)
