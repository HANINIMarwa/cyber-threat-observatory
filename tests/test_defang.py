from tools.defang import defang


def test_url_scheme_and_host():
    assert defang("http://115.49.225.181:37303/i") == "hxxp://115[.]49[.]225[.]181:37303/i"
    assert defang("https://evil.example.com/a.b/c.exe") == "hxxps://evil[.]example[.]com/a.b/c.exe"


def test_bare_domains_and_ips_in_text():
    assert defang("see jssor.com and 10.0.0.1") == "see jssor[.]com and 10[.]0[.]0[.]1"


def test_idempotent_and_safe_on_other_text():
    once = defang("https://a.b.com/x and NATS.io")
    assert defang(once) == once
    assert defang("CVE-2026-1234: version 1.2.3 of lib") == "CVE-2026-1234: version 1.2.3 of lib"
    assert defang(None) is None
