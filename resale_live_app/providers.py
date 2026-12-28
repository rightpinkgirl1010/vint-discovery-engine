"""Free-only provider boundary for the standalone resale search app.

Paid scraper and metered search integrations are deliberately not implemented.
The UI keeps manual marketplace search links; no external provider requests occur.
"""

FOUR = ("Poshmark", "Mercari", "Depop", "Vinted")


def apify_search(query):
    return [], [
        {"platform": platform, "status": "disabled_by_zero_cost_policy",
         "message": "Automated scraping is disabled. Use the manual marketplace search link."}
        for platform in FOUR
    ]


def facebook_search(query):
    return [], {
        "platform": "Facebook",
        "status": "disabled_by_zero_cost_policy",
        "message": "Automated SearchAPI.io calls are disabled. Use Facebook Marketplace manually.",
    }
