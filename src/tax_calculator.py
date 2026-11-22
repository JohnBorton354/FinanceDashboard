"""
Tax Calculator
Pure tax-math functions shared by the API. Extracted from the (now removed)
Tkinter taxes_tab.py so the web app has one real implementation instead of
a duplicated, simplified reimplementation in the frontend.
"""

from typing import Dict, List

# Federal Tax Brackets by Year (2017-2027)
# Format: {year: {filing_status: [(bracket_limit, rate), ...]}}
FEDERAL_TAX_BRACKETS_BY_YEAR = {
    2017: {
        "Single": [
            (9325, 0.10), (37950, 0.15), (91900, 0.25), (191650, 0.28),
            (416700, 0.33), (418400, 0.35), (float('inf'), 0.396)
        ],
        "Married Filing Jointly": [
            (18650, 0.10), (75900, 0.15), (153100, 0.25), (233350, 0.28),
            (416700, 0.33), (470700, 0.35), (float('inf'), 0.396)
        ],
        "Married Filing Separately": [
            (9325, 0.10), (37950, 0.15), (76550, 0.25), (116675, 0.28),
            (208350, 0.33), (235350, 0.35), (float('inf'), 0.396)
        ],
        "Head of Household": [
            (13350, 0.10), (50800, 0.15), (131200, 0.25), (212500, 0.28),
            (416700, 0.33), (444550, 0.35), (float('inf'), 0.396)
        ]
    },
    2018: {
        "Single": [
            (9525, 0.10), (38700, 0.12), (82500, 0.22), (157500, 0.24),
            (200000, 0.32), (500000, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (19050, 0.10), (77400, 0.12), (165000, 0.22), (315000, 0.24),
            (400000, 0.32), (600000, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (9525, 0.10), (38700, 0.12), (82500, 0.22), (157500, 0.24),
            (200000, 0.32), (300000, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (13600, 0.10), (51800, 0.12), (82500, 0.22), (157500, 0.24),
            (200000, 0.32), (500000, 0.35), (float('inf'), 0.37)
        ]
    },
    2019: {
        "Single": [
            (9700, 0.10), (39475, 0.12), (84200, 0.22), (160725, 0.24),
            (204100, 0.32), (510300, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (19400, 0.10), (78950, 0.12), (168400, 0.22), (321450, 0.24),
            (408200, 0.32), (612350, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (9700, 0.10), (39475, 0.12), (84200, 0.22), (160725, 0.24),
            (204100, 0.32), (306175, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (13850, 0.10), (52850, 0.12), (84200, 0.22), (160700, 0.24),
            (204100, 0.32), (510300, 0.35), (float('inf'), 0.37)
        ]
    },
    2020: {
        "Single": [
            (9875, 0.10), (40125, 0.12), (85525, 0.22), (163300, 0.24),
            (207350, 0.32), (518400, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (19750, 0.10), (80250, 0.12), (171050, 0.22), (326600, 0.24),
            (414700, 0.32), (622050, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (9875, 0.10), (40125, 0.12), (85525, 0.22), (163300, 0.24),
            (207350, 0.32), (311025, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (14100, 0.10), (53700, 0.12), (85500, 0.22), (163300, 0.24),
            (207350, 0.32), (518400, 0.35), (float('inf'), 0.37)
        ]
    },
    2021: {
        "Single": [
            (9950, 0.10), (40525, 0.12), (86375, 0.22), (164925, 0.24),
            (209425, 0.32), (523600, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (19900, 0.10), (81050, 0.12), (172750, 0.22), (329850, 0.24),
            (418850, 0.32), (628300, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (9950, 0.10), (40525, 0.12), (86375, 0.22), (164925, 0.24),
            (209425, 0.32), (314150, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (14200, 0.10), (54200, 0.12), (86350, 0.22), (164900, 0.24),
            (209400, 0.32), (523600, 0.35), (float('inf'), 0.37)
        ]
    },
    2022: {
        "Single": [
            (10275, 0.10), (41775, 0.12), (89075, 0.22), (170050, 0.24),
            (215950, 0.32), (539900, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (20550, 0.10), (83550, 0.12), (178150, 0.22), (340100, 0.24),
            (431900, 0.32), (647850, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (10275, 0.10), (41775, 0.12), (89075, 0.22), (170050, 0.24),
            (215950, 0.32), (323925, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (14650, 0.10), (55900, 0.12), (89050, 0.22), (170050, 0.24),
            (215950, 0.32), (539900, 0.35), (float('inf'), 0.37)
        ]
    },
    2023: {
        "Single": [
            (11000, 0.10), (44725, 0.12), (95375, 0.22), (182100, 0.24),
            (231250, 0.32), (578125, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (22000, 0.10), (89450, 0.12), (190750, 0.22), (364200, 0.24),
            (462500, 0.32), (693750, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (11000, 0.10), (44725, 0.12), (95375, 0.22), (182100, 0.24),
            (231250, 0.32), (346875, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (15700, 0.10), (59850, 0.12), (95350, 0.22), (182100, 0.24),
            (231250, 0.32), (578100, 0.35), (float('inf'), 0.37)
        ]
    },
    2024: {
        "Single": [
            (11600, 0.10), (47150, 0.12), (100525, 0.22), (191950, 0.24),
            (243725, 0.32), (609350, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (23200, 0.10), (94300, 0.12), (201050, 0.22), (383900, 0.24),
            (487450, 0.32), (731200, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (11600, 0.10), (47150, 0.12), (100525, 0.22), (191950, 0.24),
            (243725, 0.32), (365600, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (16550, 0.10), (63100, 0.12), (100500, 0.22), (191950, 0.24),
            (243700, 0.32), (609350, 0.35), (float('inf'), 0.37)
        ]
    },
    2025: {
        "Single": [
            (11925, 0.10), (48475, 0.12), (103350, 0.22), (197300, 0.24),
            (250525, 0.32), (626350, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (23850, 0.10), (96950, 0.12), (206700, 0.22), (394600, 0.24),
            (501050, 0.32), (751600, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (11925, 0.10), (48475, 0.12), (103350, 0.22), (197300, 0.24),
            (250525, 0.32), (375800, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (17000, 0.10), (64850, 0.12), (103350, 0.22), (197300, 0.24),
            (250500, 0.32), (626350, 0.35), (float('inf'), 0.37)
        ]
    },
    2026: {
        "Single": [
            (12250, 0.10), (49800, 0.12), (106200, 0.22), (202700, 0.24),
            (257400, 0.32), (643500, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (24500, 0.10), (99600, 0.12), (212400, 0.22), (405400, 0.24),
            (514800, 0.32), (772200, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (12250, 0.10), (49800, 0.12), (106200, 0.22), (202700, 0.24),
            (257400, 0.32), (386100, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (17450, 0.10), (66650, 0.12), (106200, 0.22), (202700, 0.24),
            (257400, 0.32), (643500, 0.35), (float('inf'), 0.37)
        ]
    },
    2027: {
        "Single": [
            (12600, 0.10), (51175, 0.12), (109150, 0.22), (208350, 0.24),
            (264550, 0.32), (661350, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Jointly": [
            (25200, 0.10), (102350, 0.12), (218300, 0.22), (416700, 0.24),
            (529100, 0.32), (793700, 0.35), (float('inf'), 0.37)
        ],
        "Married Filing Separately": [
            (12600, 0.10), (51175, 0.12), (109150, 0.22), (208350, 0.24),
            (264550, 0.32), (396850, 0.35), (float('inf'), 0.37)
        ],
        "Head of Household": [
            (17950, 0.10), (68500, 0.12), (109150, 0.22), (208350, 0.24),
            (264550, 0.32), (661350, 0.35), (float('inf'), 0.37)
        ]
    }
}

STANDARD_DEDUCTIONS_BY_YEAR = {
    2017: {"Single": 6350, "Married Filing Jointly": 12700, "Married Filing Separately": 6350, "Head of Household": 9350},
    2018: {"Single": 12000, "Married Filing Jointly": 24000, "Married Filing Separately": 12000, "Head of Household": 18000},
    2019: {"Single": 12200, "Married Filing Jointly": 24400, "Married Filing Separately": 12200, "Head of Household": 18350},
    2020: {"Single": 12400, "Married Filing Jointly": 24800, "Married Filing Separately": 12400, "Head of Household": 18650},
    2021: {"Single": 12550, "Married Filing Jointly": 25100, "Married Filing Separately": 12550, "Head of Household": 18800},
    2022: {"Single": 12950, "Married Filing Jointly": 25900, "Married Filing Separately": 12950, "Head of Household": 19400},
    2023: {"Single": 13850, "Married Filing Jointly": 27700, "Married Filing Separately": 13850, "Head of Household": 20800},
    2024: {"Single": 14600, "Married Filing Jointly": 29200, "Married Filing Separately": 14600, "Head of Household": 21900},
    2025: {"Single": 15000, "Married Filing Jointly": 30000, "Married Filing Separately": 15000, "Head of Household": 22500},
    2026: {"Single": 15400, "Married Filing Jointly": 30800, "Married Filing Separately": 15400, "Head of Household": 23100},
    2027: {"Single": 15850, "Married Filing Jointly": 31700, "Married Filing Separately": 15850, "Head of Household": 23750}
}

SOCIAL_SECURITY_WAGE_BASE_BY_YEAR = {
    2017: 127200, 2018: 128400, 2019: 132900, 2020: 137700, 2021: 142800,
    2022: 147000, 2023: 160200, 2024: 168600, 2025: 176100,
    2026: 183900,  # Projected
    2027: 192000   # Projected
}

SOCIAL_SECURITY_RATE = 0.062
MEDICARE_RATE = 0.0145
MEDICARE_ADDITIONAL_RATE = 0.009
MEDICARE_ADDITIONAL_THRESHOLD = {
    "Single": 200000,
    "Married Filing Jointly": 250000,
    "Married Filing Separately": 125000,
    "Head of Household": 200000
}

CHILD_TAX_CREDIT_BY_YEAR = {
    2017: 1000, 2018: 2000, 2019: 2000, 2020: 2000,
    2021: 3000, 2022: 2000, 2023: 2000, 2024: 2000, 2025: 2000,
    2026: 2000, 2027: 2000
}

CHILD_TAX_CREDIT_PHASE_OUT = {
    "Single": 200000,
    "Married Filing Jointly": 400000,
    "Married Filing Separately": 200000,
    "Head of Household": 200000
}

SALT_CAP = 10000

# 401(k)/403(b) elective deferral limit: the combined cap on employee
# contributions - pretax Traditional AND after-tax Roth together - per the
# IRS's actual rule that these share one limit, not two separate ones.
# Deliberately excludes: employer match (a separate, higher combined limit
# that doesn't share this cap) and the age-50+ catch-up allowance (this app
# doesn't track date of birth, so eligibility can't be determined).
RETIREMENT_ELECTIVE_DEFERRAL_LIMIT_BY_YEAR = {
    2017: 18000, 2018: 18500, 2019: 19000, 2020: 19500, 2021: 19500,
    2022: 20500, 2023: 22500, 2024: 23000, 2025: 23500,
    2026: 24500,  # IRS-announced
    2027: 24500,  # not yet announced - repeats 2026 as a placeholder
}

# State tax rates: {state: (flat_rate_or_None, [(bracket_limit, rate), ...])}
STATE_TAX_RATES = {
    "": (0, []),
    "Alabama": (0.05, []),
    "Alaska": (0, []),
    "Arizona": (0.025, []),
    "Arkansas": (0.047, []),
    "California": (None, [(10412, 0.01), (24684, 0.02), (38959, 0.04), (54081, 0.06), (68350, 0.08), (349137, 0.093), (418961, 0.103), (698271, 0.113), (float('inf'), 0.123)]),
    "Colorado": (0.044, []),
    "Connecticut": (None, [(10000, 0.03), (50000, 0.05), (100000, 0.055), (200000, 0.06), (250000, 0.065), (500000, 0.069), (float('inf'), 0.0699)]),
    "Delaware": (None, [(2000, 0.0), (5000, 0.022), (10000, 0.039), (20000, 0.048), (25000, 0.052), (60000, 0.0555), (float('inf'), 0.066)]),
    "Florida": (0, []),
    "Georgia": (0.0549, []),
    "Hawaii": (None, [(2400, 0.014), (4800, 0.032), (9600, 0.055), (14400, 0.064), (19200, 0.068), (24000, 0.072), (36000, 0.076), (48000, 0.079), (150000, 0.0825), (175000, 0.09), (200000, 0.10), (float('inf'), 0.11)]),
    "Idaho": (0.058, []),
    "Illinois": (0.0495, []),
    "Indiana": (0.0305, []),
    "Iowa": (None, [(6210, 0.044), (31050, 0.0482), (float('inf'), 0.057)]),
    "Kansas": (None, [(15000, 0.031), (30000, 0.0525), (float('inf'), 0.057)]),
    "Kentucky": (0.04, []),
    "Louisiana": (None, [(12500, 0.0185), (50000, 0.035), (float('inf'), 0.0425)]),
    "Maine": (None, [(24500, 0.058), (58050, 0.0675), (float('inf'), 0.0715)]),
    "Maryland": (None, [(1000, 0.02), (2000, 0.03), (3000, 0.04), (100000, 0.0475), (125000, 0.05), (150000, 0.0525), (250000, 0.055), (float('inf'), 0.0575)]),
    "Massachusetts": (0.05, []),
    "Michigan": (0.0425, []),
    "Minnesota": (None, [(30070, 0.0535), (98760, 0.068), (183340, 0.0785), (float('inf'), 0.0985)]),
    "Mississippi": (0.05, []),
    "Missouri": (None, [(1207, 0.02), (2414, 0.025), (3621, 0.03), (4828, 0.035), (6035, 0.04), (7242, 0.045), (8449, 0.05), (float('inf'), 0.0495)]),
    "Montana": (None, [(3600, 0.01), (6300, 0.02), (9700, 0.03), (13000, 0.04), (16800, 0.05), (21600, 0.06), (float('inf'), 0.0675)]),
    "Nebraska": (None, [(3700, 0.0246), (22170, 0.0351), (35730, 0.0501), (float('inf'), 0.0584)]),
    "Nevada": (0, []),
    "New Hampshire": (0, []),
    "New Jersey": (None, [(20000, 0.014), (35000, 0.0175), (40000, 0.035), (75000, 0.05525), (500000, 0.0637), (1000000, 0.0897), (float('inf'), 0.1075)]),
    "New Mexico": (None, [(5500, 0.017), (11000, 0.032), (16000, 0.047), (210000, 0.049), (float('inf'), 0.059)]),
    "New York": (None, [(8500, 0.04), (11700, 0.045), (13900, 0.0525), (80650, 0.0585), (215400, 0.0625), (1077550, 0.0685), (5000000, 0.0965), (25000000, 0.103), (float('inf'), 0.109)]),
    "North Carolina": (0.0525, []),
    "North Dakota": (None, [(44725, 0.0195), (225975, 0.025), (float('inf'), 0.029)]),
    "Ohio": (None, [(26050, 0.0), (100000, 0.02765), (float('inf'), 0.0375)]),
    "Oklahoma": (None, [(1000, 0.0025), (2500, 0.0075), (3750, 0.0175), (4900, 0.0275), (7200, 0.0375), (float('inf'), 0.0475)]),
    "Oregon": (None, [(4050, 0.0475), (10200, 0.0675), (125000, 0.0875), (float('inf'), 0.099)]),
    "Pennsylvania": (0.0307, []),
    "Rhode Island": (None, [(73450, 0.0375), (166950, 0.0475), (float('inf'), 0.0599)]),
    "South Carolina": (None, [(3200, 0.0), (16040, 0.03), (float('inf'), 0.064)]),
    "South Dakota": (0, []),
    "Tennessee": (0, []),
    "Texas": (0, []),
    "Utah": (0.0465, []),
    "Vermont": (None, [(45400, 0.0335), (110050, 0.066), (229550, 0.076), (float('inf'), 0.0875)]),
    "Virginia": (None, [(3000, 0.02), (5000, 0.03), (17000, 0.05), (float('inf'), 0.0575)]),
    "Washington": (0, []),
    "West Virginia": (None, [(10000, 0.0236), (25000, 0.0315), (40000, 0.0354), (60000, 0.0472), (float('inf'), 0.0512)]),
    "Wisconsin": (None, [(14320, 0.0354), (28640, 0.0465), (315310, 0.053), (float('inf'), 0.0765)]),
    "Wyoming": (0, []),
    "District of Columbia": (None, [(10000, 0.04), (40000, 0.06), (60000, 0.065), (250000, 0.085), (500000, 0.0925), (1000000, 0.0975), (float('inf'), 0.1075)])
}

US_STATES = [""] + sorted([s for s in STATE_TAX_RATES.keys() if s])

# City/Local income tax rates: {state: {city: (flat_rate_or_None, [(bracket_limit, rate), ...])}}
CITY_TAX_RATES = {
    "New York": {
        "": (0, []),
        "New York City": (None, [
            (12000, 0.03078), (25000, 0.03762), (50000, 0.03819), (float('inf'), 0.03876)
        ]),
        "Yonkers": (0.01959375, []),
    },
    "Ohio": {
        "": (0, []),
        "Columbus": (0.025, []), "Cleveland": (0.025, []), "Cincinnati": (0.019, []),
        "Toledo": (0.025, []), "Akron": (0.025, []), "Dayton": (0.025, []),
    },
    "Pennsylvania": {
        "": (0, []),
        "Philadelphia": (0.038, []), "Pittsburgh": (0.03, []),
        "Scranton": (0.034, []), "Reading": (0.032, []),
    },
    "Michigan": {
        "": (0, []),
        "Detroit": (0.024, []), "Grand Rapids": (0.015, []),
        "Lansing": (0.01, []), "Flint": (0.01, []),
    },
    "Maryland": {
        "": (0, []),
        "Baltimore City": (0.032, []),
    },
    "Indiana": {
        "": (0, []),
        "Marion County": (0.0202, []), "Lake County": (0.015, []), "Allen County": (0.015, []),
    },
    "Kentucky": {
        "": (0, []),
        "Louisville": (0.0225, []), "Lexington": (0.025, []),
    },
    "Alabama": {
        "": (0, []),
        "Birmingham": (0.01, []),
    },
    "Missouri": {
        "": (0, []),
        "Kansas City": (0.01, []), "St. Louis": (0.01, []),
    },
}


def get_federal_brackets(year: int, filing_status: str) -> list:
    year_data = FEDERAL_TAX_BRACKETS_BY_YEAR.get(year, FEDERAL_TAX_BRACKETS_BY_YEAR[2024])
    return year_data.get(filing_status, year_data["Single"])


def get_standard_deduction(year: int, filing_status: str) -> float:
    year_data = STANDARD_DEDUCTIONS_BY_YEAR.get(year, STANDARD_DEDUCTIONS_BY_YEAR[2024])
    return year_data.get(filing_status, year_data["Single"])


def get_ss_wage_base(year: int) -> float:
    return SOCIAL_SECURITY_WAGE_BASE_BY_YEAR.get(year, SOCIAL_SECURITY_WAGE_BASE_BY_YEAR[2024])


def get_child_tax_credit(year: int) -> float:
    return CHILD_TAX_CREDIT_BY_YEAR.get(year, 2000)


def get_cities_for_state(state: str) -> list:
    if state in CITY_TAX_RATES:
        return [""] + sorted([c for c in CITY_TAX_RATES[state].keys() if c])
    return [""]


def _brackets_to_dicts(brackets: list) -> list:
    # float('inf') isn't valid JSON (json.dumps emits the non-standard token
    # `Infinity`, which browsers' JSON.parse rejects) - use None for "no upper limit".
    return [{'limit': None if limit == float('inf') else limit, 'rate': rate} for limit, rate in brackets]


def get_retirement_deferral_limit(year: int) -> float:
    """401(k)/403(b) combined Traditional+Roth employee elective deferral
    limit for a year, falling back to the latest known year for anything
    beyond this module's table (matches get_federal_brackets's pattern)."""
    if year in RETIREMENT_ELECTIVE_DEFERRAL_LIMIT_BY_YEAR:
        return RETIREMENT_ELECTIVE_DEFERRAL_LIMIT_BY_YEAR[year]
    latest_year = max(RETIREMENT_ELECTIVE_DEFERRAL_LIMIT_BY_YEAR)
    return RETIREMENT_ELECTIVE_DEFERRAL_LIMIT_BY_YEAR[latest_year]


def get_state_rate_info(state: str) -> Dict:
    """JSON-friendly view of a state's tax rate, for display next to a job."""
    flat_rate, brackets = STATE_TAX_RATES.get(state, (0, []))
    return {'flat_rate': flat_rate, 'brackets': _brackets_to_dicts(brackets)}


def get_federal_brackets_formatted(year: int, filing_status: str) -> list:
    """JSON-friendly view of the federal brackets for a year/filing status."""
    return _brackets_to_dicts(get_federal_brackets(year, filing_status))


def _job_pct_dollars(job: Dict, pct_key: str) -> float:
    """Dollar amount a percent-of-salary contribution field computes to for
    one job (e.g. retirement_pct_traditional=10 on a $120k salary -> $12,000)."""
    return job.get('salary', 0) * job.get(pct_key, 0) / 100


def _bracket_tax(taxable_income: float, brackets: list) -> float:
    tax = 0
    prev_bracket = 0
    for bracket_limit, rate in brackets:
        if taxable_income <= bracket_limit:
            tax += (taxable_income - prev_bracket) * rate
            break
        else:
            tax += (bracket_limit - prev_bracket) * rate
            prev_bracket = bracket_limit
    return max(0, tax)


def _bracket_breakdown(taxable_income: float, brackets: list) -> list:
    """Per-bracket detail (amount taxed in that bracket, tax from that slice)
    for display - e.g. "hover over Federal Tax to see the computation"."""
    breakdown = []
    prev_bracket = 0
    remaining = max(0, taxable_income)
    for bracket_limit, rate in brackets:
        if remaining <= 0:
            break
        bracket_width = bracket_limit - prev_bracket
        taxed_amount = min(remaining, bracket_width)
        breakdown.append({
            'bracket_start': prev_bracket,
            'bracket_end': None if bracket_limit == float('inf') else bracket_limit,
            'rate': rate,
            'taxed_amount': taxed_amount,
            'tax': taxed_amount * rate,
        })
        remaining -= taxed_amount
        prev_bracket = bracket_limit
    return breakdown


def calculate_bonus_federal_tax(bonus: float) -> float:
    """IRS supplemental wage tax rate: 22% up to $1M, 37% above"""
    if bonus <= 0:
        return 0
    if bonus <= 1000000:
        return bonus * 0.22
    return (1000000 * 0.22) + ((bonus - 1000000) * 0.37)


def calculate_state_tax(taxable_income: float, state: str) -> float:
    """Calculate state income tax"""
    if state not in STATE_TAX_RATES or not state:
        return 0
    flat_rate, brackets = STATE_TAX_RATES[state]
    if flat_rate is not None:
        return taxable_income * flat_rate
    return _bracket_tax(taxable_income, brackets)


def calculate_city_tax(taxable_income: float, state: str, city: str) -> float:
    """Calculate city/local income tax"""
    if not state or not city or state not in CITY_TAX_RATES:
        return 0
    city_rates = CITY_TAX_RATES[state]
    if city not in city_rates:
        return 0
    flat_rate, brackets = city_rates[city]
    if flat_rate is not None:
        return taxable_income * flat_rate
    return _bracket_tax(taxable_income, brackets)


def _inflate_brackets(brackets: list, factor: float) -> list:
    """Scale bracket dollar limits by an inflation factor, leaving the
    marginal rates unchanged - mirrors how the IRS actually cost-of-living
    adjusts bracket thresholds and the standard deduction each year."""
    return [(limit if limit == float('inf') else limit * factor, rate) for limit, rate in brackets]


def calculate_retirement_withdrawal_tax(
    annual_withdrawal: float,
    years_until_retirement: int,
    inflation_rate: float,
    filing_status: str,
    state: str = "",
) -> Dict:
    """Project the tax on a given annual retirement withdrawal, inflating both
    the withdrawal amount and the federal/state brackets + standard deduction
    forward by `years_until_retirement` years at `inflation_rate` (e.g. 0.025
    for 2.5%/year) from the latest year this module has real bracket data for.

    Traditional 401(k)/IRA withdrawals are taxed as ordinary income (federal +
    state, no FICA - payroll tax doesn't apply to retirement distributions).
    Roth withdrawals are qualified distributions of money already taxed going
    in, so they owe nothing on the way out.
    """
    base_year = max(FEDERAL_TAX_BRACKETS_BY_YEAR.keys())
    factor = (1 + inflation_rate) ** years_until_retirement

    future_withdrawal = annual_withdrawal * factor
    inflated_standard_deduction = get_standard_deduction(base_year, filing_status) * factor
    inflated_federal_brackets = _inflate_brackets(get_federal_brackets(base_year, filing_status), factor)

    taxable = max(0, future_withdrawal - inflated_standard_deduction)
    federal_tax = _bracket_tax(taxable, inflated_federal_brackets)

    flat_rate, state_brackets = STATE_TAX_RATES.get(state, (0, []))
    if flat_rate is not None:
        state_tax = taxable * flat_rate
    else:
        state_tax = _bracket_tax(taxable, _inflate_brackets(state_brackets, factor))

    traditional_tax = federal_tax + state_tax
    traditional_net = future_withdrawal - traditional_tax
    roth_net = future_withdrawal

    return {
        'years_until_retirement': years_until_retirement,
        'inflation_rate': inflation_rate,
        'base_year': base_year,
        'future_withdrawal': future_withdrawal,
        'inflated_standard_deduction': inflated_standard_deduction,
        'inflated_federal_brackets': _brackets_to_dicts(inflated_federal_brackets),
        'taxable_income': taxable,
        'traditional': {
            'federal_tax': federal_tax,
            'state_tax': state_tax,
            'total_tax': traditional_tax,
            'net_spendable': traditional_net,
            'effective_rate': (traditional_tax / future_withdrawal * 100) if future_withdrawal > 0 else 0,
        },
        'roth': {
            'federal_tax': 0,
            'state_tax': 0,
            'total_tax': 0,
            'net_spendable': roth_net,
            'effective_rate': 0,
        },
        'roth_advantage': traditional_tax,
    }


def calculate_child_tax_credit(agi: float, dependents: int, filing_status: str, year: int) -> float:
    if dependents <= 0:
        return 0
    credit = dependents * get_child_tax_credit(year)
    phase_out_threshold = CHILD_TAX_CREDIT_PHASE_OUT.get(filing_status, 200000)
    if agi > phase_out_threshold:
        reduction = ((agi - phase_out_threshold) // 1000) * 50
        credit = max(0, credit - reduction)
    return credit


def calculate_combined_year_taxes(year_data: Dict, jobs: List[Dict]) -> Dict:
    """Calculate combined-year tax liability across one or more jobs, plus a
    per-job breakdown.

    year_data: filing_status, dependents, deduction_type ('standard'/'itemized'),
        other_credits, year
    jobs: list of dicts with id/label, state, city, salary, bonus, other_income,
        retirement_pct_traditional, retirement_pct_roth, employer_match_pct,
        hsa_contrib, ira_contrib, other_pretax, mortgage_interest, salt,
        charitable, medical, other_itemized, hsa_employer_contrib

    retirement_pct_traditional/retirement_pct_roth/employer_match_pct are each
    a percent of that job's own salary (10 means 10%) - dollar amounts are
    computed here as job salary * pct/100. Traditional and Roth can both be
    nonzero on the same job (a split contribution).

    employer_match_pct and hsa_employer_contrib are never part of the
    employee's gross pay, so the dollars they compute to are deliberately
    excluded from pretax_deductions/AGI/taxable income below - they only feed
    the separate `retirement_contributions`/`hsa_contributions` stats, never
    the tax math.

    Only the traditional share of retirement_pct reduces AGI. The roth share
    is taxed as ordinary income now (no AGI reduction) - it still leaves the
    paycheck like any other contribution, so it's excluded from
    pretax_deductions but still subtracted in the take_home figure below.

    Federal tax, FICA, and credits apply once to combined income across all jobs
    (tax liability depends on total income, not employer count - the Social
    Security wage base cap applies to the combined total for the same reason).
    State/city tax is computed per job against that job's own rate, using each
    job's share of combined taxable income (job_gross / total_gross) - this is
    what makes a mid-year move to a new state produce a sensible result.

    IRA contribution and itemized-deduction amounts are entered per job (not per
    year) and summed here before any caps/thresholds are applied, since those
    caps (the $10k SALT cap, the 7.5%-of-AGI medical threshold) apply once to the
    whole return, not once per job.
    """
    year = year_data['year']
    filing_status = year_data.get('filing_status', 'Single')
    dependents = year_data.get('dependents', 0)

    combined_salary = sum(j.get('salary', 0) for j in jobs)
    combined_bonus = sum(j.get('bonus', 0) for j in jobs)
    combined_other_income = sum(j.get('other_income', 0) for j in jobs)
    combined_retirement_traditional = sum(_job_pct_dollars(j, 'retirement_pct_traditional') for j in jobs)
    combined_retirement_roth = sum(_job_pct_dollars(j, 'retirement_pct_roth') for j in jobs)
    combined_retirement_total = combined_retirement_traditional + combined_retirement_roth
    combined_hsa = sum(j.get('hsa_contrib', 0) for j in jobs)
    combined_ira = sum(j.get('ira_contrib', 0) for j in jobs)
    combined_other_pretax = sum(j.get('other_pretax', 0) for j in jobs)
    combined_employer_match = sum(_job_pct_dollars(j, 'employer_match_pct') for j in jobs)
    combined_hsa_employer = sum(j.get('hsa_employer_contrib', 0) for j in jobs)
    gross_income = combined_salary + combined_bonus + combined_other_income

    # Only traditional retirement contributions reduce AGI - Roth contributions
    # are taxed as ordinary income now, so they're left out here but still
    # counted in paycheck_deductions below (they still leave the paycheck).
    pretax_deductions = (
        combined_retirement_traditional + combined_hsa + combined_ira + combined_other_pretax
    )
    agi = gross_income - pretax_deductions

    if year_data.get('deduction_type') == 'itemized':
        combined_mortgage_interest = sum(j.get('mortgage_interest', 0) for j in jobs)
        combined_salt = sum(j.get('salt', 0) for j in jobs)
        combined_charitable = sum(j.get('charitable', 0) for j in jobs)
        combined_medical = sum(j.get('medical', 0) for j in jobs)
        combined_other_itemized = sum(j.get('other_itemized', 0) for j in jobs)

        medical_deduction = max(0, combined_medical - (agi * 0.075))
        deduction = (
            combined_mortgage_interest +
            min(combined_salt, SALT_CAP) +
            combined_charitable +
            medical_deduction +
            combined_other_itemized
        )
    else:
        deduction = get_standard_deduction(year, filing_status)

    regular_taxable_income = max(0, agi - combined_bonus - deduction)
    total_taxable_income = max(0, agi - deduction)

    federal_bracket_breakdown = _bracket_breakdown(
        regular_taxable_income, get_federal_brackets(year, filing_status)
    )
    federal_tax_regular = sum(b['tax'] for b in federal_bracket_breakdown)
    federal_tax_bonus = calculate_bonus_federal_tax(combined_bonus)
    federal_tax = federal_tax_regular + federal_tax_bonus

    bonus_detail = None
    if combined_bonus > 0:
        bonus_under_1m = min(combined_bonus, 1000000)
        bonus_over_1m = max(0, combined_bonus - 1000000)
        bonus_detail = {
            'amount_under_1m': bonus_under_1m,
            'rate_under_1m': 0.22,
            'tax_under_1m': bonus_under_1m * 0.22,
            'amount_over_1m': bonus_over_1m,
            'rate_over_1m': 0.37,
            'tax_over_1m': bonus_over_1m * 0.37,
        }

    ss_wage_base = get_ss_wage_base(year)
    ss_taxable = min(gross_income, ss_wage_base)
    social_security = ss_taxable * SOCIAL_SECURITY_RATE
    social_security_detail = {
        'wage_base': ss_wage_base,
        'taxable_amount': ss_taxable,
        'rate': SOCIAL_SECURITY_RATE,
        'tax': social_security,
        'capped': gross_income > ss_wage_base,
    }

    medicare_base = gross_income * MEDICARE_RATE
    medicare_threshold = MEDICARE_ADDITIONAL_THRESHOLD.get(filing_status, 200000)
    medicare_additional_amount = max(0, gross_income - medicare_threshold)
    medicare_additional_tax = medicare_additional_amount * MEDICARE_ADDITIONAL_RATE
    medicare = medicare_base + medicare_additional_tax
    medicare_detail = {
        'taxable_amount': gross_income,
        'rate': MEDICARE_RATE,
        'tax': medicare_base,
        'additional': {
            'threshold': medicare_threshold,
            'amount_over_threshold': medicare_additional_amount,
            'rate': MEDICARE_ADDITIONAL_RATE,
            'tax': medicare_additional_tax,
        } if medicare_additional_amount > 0 else None,
    }
    fica = social_security + medicare

    child_credit = calculate_child_tax_credit(agi, dependents, filing_status, year)
    total_credits = child_credit + year_data.get('other_credits', 0)
    federal_tax_after_credits = max(0, federal_tax - total_credits)

    job_breakdowns = []
    state_tax = 0.0
    city_tax = 0.0
    num_jobs = max(1, len(jobs))
    for job in jobs:
        job_gross = job.get('salary', 0) + job.get('bonus', 0) + job.get('other_income', 0)
        job_share = (job_gross / gross_income) if gross_income > 0 else (1 / num_jobs)
        job_taxable = total_taxable_income * job_share

        job_state_tax = calculate_state_tax(job_taxable, job.get('state', ''))
        job_city_tax = calculate_city_tax(job_taxable, job.get('state', ''), job.get('city', ''))
        state_tax += job_state_tax
        city_tax += job_city_tax

        job_federal_fica_share = (federal_tax_after_credits + fica) * job_share
        job_retirement_traditional = _job_pct_dollars(job, 'retirement_pct_traditional')
        job_retirement_roth = _job_pct_dollars(job, 'retirement_pct_roth')
        job_retirement_employee = job_retirement_traditional + job_retirement_roth
        # Everything that actually leaves this job's paycheck, regardless of
        # tax treatment - a Roth 401k contribution still isn't take-home cash
        # even though (unlike traditional) it doesn't reduce taxable income.
        job_paycheck_deductions = (
            job_retirement_employee + job.get('hsa_contrib', 0) +
            job.get('ira_contrib', 0) + job.get('other_pretax', 0)
        )
        job_total_tax = job_federal_fica_share + job_state_tax + job_city_tax
        job_employer_match = _job_pct_dollars(job, 'employer_match_pct')
        job_hsa_employer_contrib = job.get('hsa_employer_contrib', 0)
        job_breakdowns.append({
            'id': job.get('id'),
            'label': job.get('label', ''),
            'state': job.get('state', ''),
            'city': job.get('city', ''),
            'gross_income': job_gross,
            'allocated_federal_fica': job_federal_fica_share,
            'state_tax': job_state_tax,
            'city_tax': job_city_tax,
            'total_tax': job_total_tax,
            'take_home': job_gross - job_total_tax - job_paycheck_deductions,
            'state_rate': get_state_rate_info(job.get('state', '')),
            'retirement_traditional_dollars': job_retirement_traditional,
            'retirement_roth_dollars': job_retirement_roth,
            'employer_match': job_employer_match,
            'total_retirement_contribution': job_retirement_employee + job_employer_match,
            'hsa_employer_contrib': job_hsa_employer_contrib,
            'total_hsa_contribution': job.get('hsa_contrib', 0) + job_hsa_employer_contrib,
        })

    total_tax = federal_tax_after_credits + state_tax + city_tax + fica

    # Everything that actually leaves the paycheck, not just what reduces
    # taxable income - a Roth 401k contribution isn't take-home cash either,
    # it just doesn't get the AGI reduction a traditional contribution does.
    paycheck_deductions = (
        combined_retirement_total + combined_hsa + combined_ira + combined_other_pretax
    )
    take_home = gross_income - total_tax - paycheck_deductions

    # Total economic value retained for the year, regardless of which
    # "account" it ends up in (take-home cash, a pretax retirement/HSA
    # balance, or an employer contribution that was never part of pay at
    # all): everything earned minus taxes, plus whatever the employer added
    # on top. Equivalent to take_home + every pretax contribution (employee
    # and employer) added back - gross_income - total_tax is just the
    # simpler way to derive the same number without re-summing every
    # deduction bucket by hand.
    net_worth_increase = gross_income - total_tax + combined_employer_match + combined_hsa_employer

    return {
        'year': year,
        'gross_income': gross_income,
        'agi': agi,
        'taxable_income': total_taxable_income,
        'federal_tax': federal_tax_after_credits,
        'state_tax': state_tax,
        'city_tax': city_tax,
        'social_security': social_security,
        'medicare': medicare,
        'fica': fica,
        'total_tax': total_tax,
        'credits': total_credits,
        'take_home': take_home,
        'net_worth_increase': net_worth_increase,
        'effective_rate': (total_tax / gross_income * 100) if gross_income > 0 else 0,
        'jobs': job_breakdowns,
        # Informational only - employer_match/hsa_employer_contrib are excluded
        # from pretax_deductions/agi/taxable_income above since they were never
        # part of the employee's pay (and combined_retirement_roth is excluded
        # from pretax_deductions specifically because Roth is taxed now).
        'retirement_contributions': {
            'employee': combined_retirement_total,
            'employee_traditional': combined_retirement_traditional,
            'employee_roth': combined_retirement_roth,
            'employer_match': combined_employer_match,
            'total': combined_retirement_total + combined_employer_match,
        },
        'hsa_contributions': {
            'employee': combined_hsa,
            'employer': combined_hsa_employer,
            'total': combined_hsa + combined_hsa_employer,
        },
        'federal_tax_detail': {
            'brackets': federal_bracket_breakdown,
            'regular_tax': federal_tax_regular,
            'bonus': bonus_detail,
            'credits': total_credits,
        },
        'social_security_detail': social_security_detail,
        'medicare_detail': medicare_detail,
    }
