"""
Taxes Tab
Standalone tax calculator with user-entered income, deductions, and tax factors.
"""

import tkinter as tk
from tkinter import messagebox, filedialog
import ttkbootstrap as ttk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import json
import csv
import os
from datetime import datetime
from typing import Callable, Dict, List, Optional
from Logger import Logger
from scaling import FontSizes, get_scaled_font


# Federal Tax Brackets by Year (2017-2027)
# Format: {year: {filing_status: [(bracket_limit, rate), ...]}}
FEDERAL_TAX_BRACKETS_BY_YEAR = {
    # 2017 - Pre-TCJA brackets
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
    # 2018 - First year of TCJA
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
    # 2019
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
    # 2020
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
    # 2021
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
    # 2022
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
    # 2023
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
    # 2024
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
    # 2025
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
    # 2026 (projected - assuming TCJA extension with inflation adjustments)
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
    # 2027 (projected - assuming TCJA extension with inflation adjustments)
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

# Standard Deductions by Year (2017-2027)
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

# Social Security Wage Base by Year (2017-2027)
SOCIAL_SECURITY_WAGE_BASE_BY_YEAR = {
    2017: 127200,
    2018: 128400,
    2019: 132900,
    2020: 137700,
    2021: 142800,
    2022: 147000,
    2023: 160200,
    2024: 168600,
    2025: 176100,
    2026: 183900,  # Projected
    2027: 192000   # Projected
}

# Social Security and Medicare rates (constant)
SOCIAL_SECURITY_RATE = 0.062
MEDICARE_RATE = 0.0145
MEDICARE_ADDITIONAL_RATE = 0.009
MEDICARE_ADDITIONAL_THRESHOLD = {
    "Single": 200000,
    "Married Filing Jointly": 250000,
    "Married Filing Separately": 125000,
    "Head of Household": 200000
}

# Child Tax Credit by Year
CHILD_TAX_CREDIT_BY_YEAR = {
    2017: 1000,  # Pre-TCJA
    2018: 2000,  # TCJA increased it
    2019: 2000,
    2020: 2000,
    2021: 3000,  # Temporarily increased (3600 for under 6)
    2022: 2000,
    2023: 2000,
    2024: 2000,
    2025: 2000,
    2026: 2000,  # Projected
    2027: 2000   # Projected
}

CHILD_TAX_CREDIT_PHASE_OUT = {
    "Single": 200000,
    "Married Filing Jointly": 400000,
    "Married Filing Separately": 200000,
    "Head of Household": 200000
}

# Helper functions to get year-specific values
def get_federal_brackets(year: int, filing_status: str) -> list:
    """Get federal tax brackets for a specific year and filing status."""
    # Default to 2024 if year not found
    year_data = FEDERAL_TAX_BRACKETS_BY_YEAR.get(year, FEDERAL_TAX_BRACKETS_BY_YEAR[2024])
    return year_data.get(filing_status, year_data["Single"])

def get_standard_deduction(year: int, filing_status: str) -> float:
    """Get standard deduction for a specific year and filing status."""
    year_data = STANDARD_DEDUCTIONS_BY_YEAR.get(year, STANDARD_DEDUCTIONS_BY_YEAR[2024])
    return year_data.get(filing_status, year_data["Single"])

def get_ss_wage_base(year: int) -> float:
    """Get Social Security wage base for a specific year."""
    return SOCIAL_SECURITY_WAGE_BASE_BY_YEAR.get(year, SOCIAL_SECURITY_WAGE_BASE_BY_YEAR[2024])

def get_child_tax_credit(year: int) -> float:
    """Get Child Tax Credit amount for a specific year."""
    return CHILD_TAX_CREDIT_BY_YEAR.get(year, 2000)

# State tax rates (simplified)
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

# City/Local income tax rates
# Format: {state: {city: (flat_rate, brackets)}} - same format as state tax
CITY_TAX_RATES = {
    "New York": {
        "": (0, []),
        "New York City": (None, [
            (12000, 0.03078),
            (25000, 0.03762),
            (50000, 0.03819),
            (float('inf'), 0.03876)
        ]),
        "Yonkers": (0.01959375, []),  # 16.75% of state tax, simplified as ~1.96% flat
    },
    "Ohio": {
        "": (0, []),
        "Columbus": (0.025, []),
        "Cleveland": (0.025, []),
        "Cincinnati": (0.019, []),
        "Toledo": (0.025, []),
        "Akron": (0.025, []),
        "Dayton": (0.025, []),
    },
    "Pennsylvania": {
        "": (0, []),
        "Philadelphia": (0.038, []),
        "Pittsburgh": (0.03, []),
        "Scranton": (0.034, []),
        "Reading": (0.032, []),
    },
    "Michigan": {
        "": (0, []),
        "Detroit": (0.024, []),
        "Grand Rapids": (0.015, []),
        "Lansing": (0.01, []),
        "Flint": (0.01, []),
    },
    "Maryland": {
        "": (0, []),
        "Baltimore City": (0.032, []),
        # MD counties have local taxes but simplified here
    },
    "Indiana": {
        "": (0, []),
        # Indiana counties have local taxes, some examples
        "Marion County": (0.0202, []),
        "Lake County": (0.015, []),
        "Allen County": (0.015, []),
    },
    "Kentucky": {
        "": (0, []),
        "Louisville": (0.0225, []),
        "Lexington": (0.025, []),
    },
    "Alabama": {
        "": (0, []),
        "Birmingham": (0.01, []),
    },
    "Missouri": {
        "": (0, []),
        "Kansas City": (0.01, []),
        "St. Louis": (0.01, []),
    },
}

def get_cities_for_state(state: str) -> list:
    """Get list of cities with local income tax for a given state."""
    if state in CITY_TAX_RATES:
        return [""] + sorted([c for c in CITY_TAX_RATES[state].keys() if c])
    return [""]


class TaxesTab:
    """Standalone tax calculator tab"""

    def __init__(self, notebook: ttk.Notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Taxes")

        # Tax data storage: {year: {salary, deductions, ...}}
        self.tax_entries: Dict[int, Dict] = {}

        # Create layout
        self._create_layout()

        # Load profile defaults for filing status, state, dependents
        self._load_profile_defaults()

        # Load saved data
        self._load_tax_data()

        # Initial calculation
        self._calculate_all_taxes()
        self.initialized = True

    def _create_layout(self):
        """Create the main layout"""
        # Main horizontal pane
        main_paned = ttk.Panedwindow(self.frame, orient="horizontal")
        main_paned.pack(fill="both", expand=True, padx=5, pady=5)

        # Left panel - Input form (larger weight for more space)
        left_frame = ttk.Frame(main_paned)
        main_paned.add(left_frame, weight=2)

        self._create_input_panel(left_frame)

        # Right panel - Results and charts
        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=3)

        self._create_results_panel(right_frame)

    def _create_input_panel(self, parent):
        """Create the input form panel"""
        # Main container frame (no scrolling)
        main_container = ttk.Frame(parent)
        main_container.pack(fill="both", expand=True, padx=5, pady=5)

        # Year selection
        year_frame = ttk.LabelFrame(main_container, text="Tax Year")
        year_frame.pack(fill="x", pady=5)

        current_year = datetime.now().year

        ttk.Label(year_frame, text="Year:").grid(row=0, column=0, sticky='w', padx=5, pady=5)
        self.year_var = tk.StringVar(value=str(current_year))
        year_entry = ttk.Entry(year_frame, textvariable=self.year_var, width=8)
        year_entry.grid(row=0, column=1, sticky='w', padx=5, pady=5)
        year_entry.bind("<FocusOut>", lambda _: self._toggle_deduction_fields())
        year_entry.bind("<Return>", lambda _: self._toggle_deduction_fields())

        btn_frame = ttk.Frame(year_frame)
        btn_frame.grid(row=0, column=2, padx=10)
        ttk.Button(btn_frame, text="Load Year", command=self._load_year_data, bootstyle="info-outline").pack(side="left", padx=2)
        ttk.Button(btn_frame, text="Remove Year", command=self._remove_year_entry, bootstyle="danger-outline").pack(side="left", padx=2)

        # Income section
        income_frame = ttk.LabelFrame(main_container, text="Income")
        income_frame.pack(fill="x", padx=5, pady=5)

        ttk.Label(income_frame, text="Gross Salary:").grid(row=0, column=0, sticky='w', padx=5, pady=3)
        self.salary_var = tk.StringVar(value="0")
        ttk.Entry(income_frame, textvariable=self.salary_var, width=15).grid(row=0, column=1, sticky='w', padx=5, pady=3)
        ttk.Label(income_frame, text="$").grid(row=0, column=2, sticky='w')

        ttk.Label(income_frame, text="Bonus Income:").grid(row=1, column=0, sticky='w', padx=5, pady=3)
        self.bonus_var = tk.StringVar(value="0")
        ttk.Entry(income_frame, textvariable=self.bonus_var, width=15).grid(row=1, column=1, sticky='w', padx=5, pady=3)
        ttk.Label(income_frame, text="$ (taxed at supplemental rate)").grid(row=1, column=2, sticky='w')

        ttk.Label(income_frame, text="Other Income:").grid(row=2, column=0, sticky='w', padx=5, pady=3)
        self.other_income_var = tk.StringVar(value="0")
        ttk.Entry(income_frame, textvariable=self.other_income_var, width=15).grid(row=2, column=1, sticky='w', padx=5, pady=3)
        ttk.Label(income_frame, text="$ (interest, dividends, etc.)").grid(row=2, column=2, sticky='w')

        # Filing status and state
        status_frame = ttk.LabelFrame(main_container, text="Filing Information")
        status_frame.pack(fill="x", padx=5, pady=5)

        ttk.Label(status_frame, text="Filing Status:").grid(row=0, column=0, sticky='w', padx=5, pady=3)
        self.filing_status_var = tk.StringVar(value="Single")
        filing_combo = ttk.Combobox(
            status_frame,
            textvariable=self.filing_status_var,
            values=["Single", "Married Filing Jointly", "Married Filing Separately", "Head of Household"],
            state="readonly",
            width=25
        )
        filing_combo.grid(row=0, column=1, sticky='w', padx=5, pady=3)
        filing_combo.bind("<<ComboboxSelected>>", lambda e: self._toggle_deduction_fields())

        ttk.Label(status_frame, text="State:").grid(row=1, column=0, sticky='w', padx=5, pady=3)
        self.state_var = tk.StringVar(value="")
        self.state_combo = ttk.Combobox(
            status_frame,
            textvariable=self.state_var,
            values=US_STATES,
            state="readonly",
            width=25
        )
        self.state_combo.grid(row=1, column=1, sticky='w', padx=5, pady=3)
        self.state_combo.bind("<<ComboboxSelected>>", self._on_state_changed)

        ttk.Label(status_frame, text="City/Locality:").grid(row=2, column=0, sticky='w', padx=5, pady=3)
        self.city_var = tk.StringVar(value="")
        self.city_combo = ttk.Combobox(
            status_frame,
            textvariable=self.city_var,
            values=[""],
            state="readonly",
            width=25
        )
        self.city_combo.grid(row=2, column=1, sticky='w', padx=5, pady=3)

        ttk.Label(status_frame, text="Dependents (children under 17):").grid(row=3, column=0, sticky='w', padx=5, pady=3)
        self.dependents_var = tk.StringVar(value="0")
        ttk.Spinbox(status_frame, from_=0, to=10, textvariable=self.dependents_var, width=5).grid(row=3, column=1, sticky='w', padx=5, pady=3)

        # Pre-tax deductions
        pretax_frame = ttk.LabelFrame(main_container, text="Pre-Tax Deductions (reduces taxable income)")
        pretax_frame.pack(fill="x", padx=5, pady=5)

        ttk.Label(pretax_frame, text="401(k)/403(b) Contributions:").grid(row=0, column=0, sticky='w', padx=5, pady=3)
        self.retirement_contrib_var = tk.StringVar(value="0")
        ttk.Entry(pretax_frame, textvariable=self.retirement_contrib_var, width=12).grid(row=0, column=1, sticky='w', padx=5, pady=3)
        ttk.Label(pretax_frame, text="$ (max $23,000 in 2024)").grid(row=0, column=2, sticky='w')

        ttk.Label(pretax_frame, text="HSA Contributions:").grid(row=1, column=0, sticky='w', padx=5, pady=3)
        self.hsa_contrib_var = tk.StringVar(value="0")
        ttk.Entry(pretax_frame, textvariable=self.hsa_contrib_var, width=12).grid(row=1, column=1, sticky='w', padx=5, pady=3)
        ttk.Label(pretax_frame, text="$ (max $4,150 individual / $8,300 family)").grid(row=1, column=2, sticky='w')

        ttk.Label(pretax_frame, text="Traditional IRA:").grid(row=2, column=0, sticky='w', padx=5, pady=3)
        self.ira_contrib_var = tk.StringVar(value="0")
        ttk.Entry(pretax_frame, textvariable=self.ira_contrib_var, width=12).grid(row=2, column=1, sticky='w', padx=5, pady=3)
        ttk.Label(pretax_frame, text="$ (max $7,000 in 2024)").grid(row=2, column=2, sticky='w')

        ttk.Label(pretax_frame, text="Other Pre-Tax Deductions:").grid(row=3, column=0, sticky='w', padx=5, pady=3)
        self.other_pretax_var = tk.StringVar(value="0")
        ttk.Entry(pretax_frame, textvariable=self.other_pretax_var, width=12).grid(row=3, column=1, sticky='w', padx=5, pady=3)

        # Deductions section
        deductions_frame = ttk.LabelFrame(main_container, text="Tax Deductions")
        deductions_frame.pack(fill="x", padx=5, pady=5)

        self.deduction_type_var = tk.StringVar(value="standard")
        ttk.Radiobutton(deductions_frame, text="Standard Deduction", variable=self.deduction_type_var,
                       value="standard", command=self._toggle_deduction_fields).grid(row=0, column=0, sticky='w', padx=5, pady=3)
        ttk.Radiobutton(deductions_frame, text="Itemized Deductions", variable=self.deduction_type_var,
                       value="itemized", command=self._toggle_deduction_fields).grid(row=0, column=1, sticky='w', padx=5, pady=3)

        self.standard_label = ttk.Label(deductions_frame, text="Standard: $14,600 (Single)")
        self.standard_label.grid(row=1, column=0, columnspan=2, sticky='w', padx=5, pady=3)

        # Itemized deduction fields
        self.itemized_frame = ttk.Frame(deductions_frame)
        self.itemized_frame.grid(row=2, column=0, columnspan=3, sticky='ew', padx=5, pady=3)

        ttk.Label(self.itemized_frame, text="Mortgage Interest:").grid(row=0, column=0, sticky='w', pady=2)
        self.mortgage_interest_var = tk.StringVar(value="0")
        ttk.Entry(self.itemized_frame, textvariable=self.mortgage_interest_var, width=12).grid(row=0, column=1, sticky='w', padx=5, pady=2)

        ttk.Label(self.itemized_frame, text="State/Local Taxes (SALT):").grid(row=1, column=0, sticky='w', pady=2)
        self.salt_var = tk.StringVar(value="0")
        ttk.Entry(self.itemized_frame, textvariable=self.salt_var, width=12).grid(row=1, column=1, sticky='w', padx=5, pady=2)
        ttk.Label(self.itemized_frame, text="$ (max $10,000)").grid(row=1, column=2, sticky='w')

        ttk.Label(self.itemized_frame, text="Charitable Donations:").grid(row=2, column=0, sticky='w', pady=2)
        self.charitable_var = tk.StringVar(value="0")
        ttk.Entry(self.itemized_frame, textvariable=self.charitable_var, width=12).grid(row=2, column=1, sticky='w', padx=5, pady=2)

        ttk.Label(self.itemized_frame, text="Medical Expenses:").grid(row=3, column=0, sticky='w', pady=2)
        self.medical_var = tk.StringVar(value="0")
        ttk.Entry(self.itemized_frame, textvariable=self.medical_var, width=12).grid(row=3, column=1, sticky='w', padx=5, pady=2)
        ttk.Label(self.itemized_frame, text="$ (over 7.5% of AGI)").grid(row=3, column=2, sticky='w')

        ttk.Label(self.itemized_frame, text="Other Itemized:").grid(row=4, column=0, sticky='w', pady=2)
        self.other_itemized_var = tk.StringVar(value="0")
        ttk.Entry(self.itemized_frame, textvariable=self.other_itemized_var, width=12).grid(row=4, column=1, sticky='w', padx=5, pady=2)

        self.itemized_frame.grid_remove()  # Hide by default

        # Tax credits
        credits_frame = ttk.LabelFrame(main_container, text="Tax Credits (directly reduces tax owed)")
        credits_frame.pack(fill="x", padx=5, pady=5)

        ttk.Label(credits_frame, text="Child Tax Credit will be auto-calculated based on dependents",
                 font=get_scaled_font("TkDefaultFont", FontSizes.TINY), foreground="gray").grid(row=0, column=0, columnspan=2, sticky='w', padx=5, pady=2)

        ttk.Label(credits_frame, text="Other Tax Credits:").grid(row=1, column=0, sticky='w', padx=5, pady=3)
        self.other_credits_var = tk.StringVar(value="0")
        ttk.Entry(credits_frame, textvariable=self.other_credits_var, width=12).grid(row=1, column=1, sticky='w', padx=5, pady=3)
        ttk.Label(credits_frame, text="$").grid(row=1, column=2, sticky='w')
        ttk.Label(credits_frame, text="(education, energy, etc.)").grid(row=1, column=3, sticky='w', padx=5)

        # Calculate button
        btn_frame = ttk.Frame(main_container)
        btn_frame.pack(fill="x", padx=5, pady=10)

        ttk.Button(btn_frame, text="Process Year", command=self._calculate_and_save,
                  bootstyle="primary").pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Clear Form", command=self._clear_form,
                  bootstyle="secondary-outline").pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Export to CSV", command=self._export_to_csv,
                  bootstyle="info-outline").pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Import from CSV", command=self._import_from_csv,
                  bootstyle="warning-outline").pack(side="left", padx=5)

    def _create_results_panel(self, parent):
        """Create the results and charts panel"""
        # Top - Year-by-year table
        table_frame = ttk.LabelFrame(parent, text="Tax Breakdown by Year")
        table_frame.pack(fill="both", expand=True, padx=5, pady=5)

        columns = ('year', 'gross_income', 'taxable_income', 'federal', 'state', 'city', 'fica', 'total_tax', 'effective_rate', 'take_home')
        self.tax_tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=8)

        self.tax_tree.heading('year', text='Year')
        self.tax_tree.heading('gross_income', text='Gross Income')
        self.tax_tree.heading('taxable_income', text='Taxable Income')
        self.tax_tree.heading('federal', text='Federal')
        self.tax_tree.heading('state', text='State')
        self.tax_tree.heading('city', text='City')
        self.tax_tree.heading('fica', text='FICA')
        self.tax_tree.heading('total_tax', text='Total Tax')
        self.tax_tree.heading('effective_rate', text='Eff. Rate')
        self.tax_tree.heading('take_home', text='Take Home')

        self.tax_tree.column('year', width=60, anchor='center')
        self.tax_tree.column('gross_income', width=95, anchor='e')
        self.tax_tree.column('taxable_income', width=95, anchor='e')
        self.tax_tree.column('federal', width=75, anchor='e')
        self.tax_tree.column('state', width=65, anchor='e')
        self.tax_tree.column('city', width=60, anchor='e')
        self.tax_tree.column('fica', width=65, anchor='e')
        self.tax_tree.column('total_tax', width=75, anchor='e')
        self.tax_tree.column('effective_rate', width=65, anchor='center')
        self.tax_tree.column('take_home', width=95, anchor='e')

        tree_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tax_tree.yview)
        self.tax_tree.configure(yscrollcommand=tree_scroll.set)

        self.tax_tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")

        self.tax_tree.bind("<<TreeviewSelect>>", self._on_table_select)
        self.tax_tree.bind("<Double-1>", self._load_year_data)

        # Bottom - Charts
        chart_frame = ttk.LabelFrame(parent, text="Tax & Income Breakdown")
        chart_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.fig, (self.ax_pie, self.ax_income) = plt.subplots(1, 2, figsize=(10, 4))
        self.fig.patch.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, chart_frame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        # Summary section
        summary_frame = ttk.LabelFrame(parent, text="Selected Year Summary")
        summary_frame.pack(fill="x", padx=5, pady=5)

        self.summary_labels = {}
        summaries = [
            ("gross", "Gross Income:"),
            ("agi", "AGI:"),
            ("taxable", "Taxable Income:"),
            ("total_tax", "Total Tax:"),
            ("credits", "Tax Credits:"),
            ("take_home", "Take Home:")
        ]

        for i, (key, label) in enumerate(summaries):
            frame = ttk.Frame(summary_frame)
            frame.pack(side="left", expand=True, padx=10, pady=5)
            ttk.Label(frame, text=label, font=get_scaled_font("TkDefaultFont", FontSizes.SMALL)).pack()
            self.summary_labels[key] = ttk.Label(frame, text="$0", font=get_scaled_font("TkDefaultFont", FontSizes.MEDIUM, "bold"))
            self.summary_labels[key].pack()

    def _toggle_deduction_fields(self):
        """Show/hide itemized deduction fields"""
        if self.deduction_type_var.get() == "itemized":
            self.itemized_frame.grid()
            self.standard_label.config(text="Using itemized deductions")
        else:
            self.itemized_frame.grid_remove()
            filing = self.filing_status_var.get()
            try:
                year = int(self.year_var.get())
            except (ValueError, AttributeError):
                year = datetime.now().year
            std = get_standard_deduction(year, filing)
            self.standard_label.config(text=f"Standard: ${std:,} ({filing}, {year})")

    def _on_state_changed(self, event=None):
        """Update city dropdown when state changes"""
        state = self.state_var.get()
        cities = get_cities_for_state(state)
        self.city_combo['values'] = cities
        self.city_var.set("")  # Clear city selection when state changes

    def _load_year_data(self, event=None):
        """Load saved data for the selected year in the tree, or the entered year"""
        # First check if there's a selection in the tree
        selection = self.tax_tree.selection()
        if selection:
            item = self.tax_tree.item(selection[0])
            year = int(item['values'][0])
        else:
            # Fall back to the year entry field
            try:
                year = int(self.year_var.get())
            except ValueError:
                messagebox.showwarning("No Selection", "Please select a year from the table or enter a valid year.")
                return

        if year in self.tax_entries:
            data = self.tax_entries[year]
            # Update the year entry to show which year is being edited
            self.year_var.set(str(year))
            self.salary_var.set(str(data.get('salary', 0)))
            self.bonus_var.set(str(data.get('bonus', 0)))
            self.other_income_var.set(str(data.get('other_income', 0)))
            self.filing_status_var.set(data.get('filing_status', 'Single'))
            self.state_var.set(data.get('state', ''))
            # Update city options for the loaded state, then set city
            self._on_state_changed()
            self.city_var.set(data.get('city', ''))
            self.dependents_var.set(str(data.get('dependents', 0)))
            self.retirement_contrib_var.set(str(data.get('retirement_contrib', 0)))
            self.hsa_contrib_var.set(str(data.get('hsa_contrib', 0)))
            self.ira_contrib_var.set(str(data.get('ira_contrib', 0)))
            self.other_pretax_var.set(str(data.get('other_pretax', 0)))
            self.deduction_type_var.set(data.get('deduction_type', 'standard'))
            self.mortgage_interest_var.set(str(data.get('mortgage_interest', 0)))
            self.salt_var.set(str(data.get('salt', 0)))
            self.charitable_var.set(str(data.get('charitable', 0)))
            self.medical_var.set(str(data.get('medical', 0)))
            self.other_itemized_var.set(str(data.get('other_itemized', 0)))
            self.other_credits_var.set(str(data.get('other_credits', 0)))
            self._toggle_deduction_fields()

    def _add_year_entry(self):
        """Save current form data for the entered year"""
        try:
            int(self.year_var.get())
        except ValueError:
            messagebox.showwarning("Invalid Year", "Please enter a valid year.")
            return
        self._calculate_and_save()
        messagebox.showinfo("Year Saved", f"Tax data for {self.year_var.get()} has been saved.")

    def _remove_year_entry(self):
        """Remove the entered year from saved data"""
        try:
            year = int(self.year_var.get())
        except ValueError:
            messagebox.showwarning("Invalid Year", "Please enter a valid year.")
            return

        if year in self.tax_entries:
            if not messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete tax data for {year}?"):
                return
            del self.tax_entries[year]
            self.data_manager.delete_tax_entry(year)
            self._calculate_all_taxes()
        else:
            messagebox.showinfo("No Data", f"No saved data found for {year}.")

    def _clear_form(self):
        """Clear the input form and load profile defaults"""
        self.salary_var.set("0")
        self.bonus_var.set("0")
        self.other_income_var.set("0")
        self.city_var.set("")
        self.retirement_contrib_var.set("0")
        self.hsa_contrib_var.set("0")
        self.ira_contrib_var.set("0")
        self.other_pretax_var.set("0")
        self.deduction_type_var.set("standard")
        self.mortgage_interest_var.set("0")
        self.salt_var.set("0")
        self.charitable_var.set("0")
        self.medical_var.set("0")
        self.other_itemized_var.set("0")
        self.other_credits_var.set("0")

        # Load defaults from profile
        try:
            profile = self.data_manager.get_user_profile()
            if profile:
                self.filing_status_var.set(profile.get('filing_status', 'Single'))
                self.state_var.set(profile.get('state', ''))
                self.dependents_var.set(profile.get('num_dependents', '0'))
            else:
                self.filing_status_var.set("Single")
                self.dependents_var.set("0")
        except Exception:
            self.filing_status_var.set("Single")
            self.dependents_var.set("0")

        self._toggle_deduction_fields()

    def _load_profile_defaults(self):
        """Load default values from user profile for filing status, state, dependents"""
        try:
            profile = self.data_manager.get_user_profile()
            if profile:
                filing = profile.get('filing_status', '')
                if filing:
                    self.filing_status_var.set(filing)
                state = profile.get('state', '')
                if state:
                    self.state_var.set(state)
                    self._on_state_changed(None)  # Update city dropdown
                dependents = profile.get('num_dependents', '0')
                self.dependents_var.set(dependents)
                self._toggle_deduction_fields()
        except Exception as e:
            self.logger.error(f"Error loading profile defaults: {e}")

    def _get_float(self, var: tk.StringVar, default: float = 0) -> float:
        """Safely get float from StringVar"""
        try:
            return float(var.get().replace(',', '').replace('$', ''))
        except:
            return default

    def _calculate_and_save(self):
        """Calculate taxes and save the entry"""
        year = int(self.year_var.get())

        # Collect form data
        data = {
            'salary': self._get_float(self.salary_var),
            'bonus': self._get_float(self.bonus_var),
            'other_income': self._get_float(self.other_income_var),
            'filing_status': self.filing_status_var.get(),
            'state': self.state_var.get(),
            'city': self.city_var.get(),
            'dependents': int(self._get_float(self.dependents_var)),
            'retirement_contrib': self._get_float(self.retirement_contrib_var),
            'hsa_contrib': self._get_float(self.hsa_contrib_var),
            'ira_contrib': self._get_float(self.ira_contrib_var),
            'other_pretax': self._get_float(self.other_pretax_var),
            'deduction_type': self.deduction_type_var.get(),
            'mortgage_interest': self._get_float(self.mortgage_interest_var),
            'salt': min(self._get_float(self.salt_var), 10000),  # SALT cap
            'charitable': self._get_float(self.charitable_var),
            'medical': self._get_float(self.medical_var),
            'other_itemized': self._get_float(self.other_itemized_var),
            'other_credits': self._get_float(self.other_credits_var)
        }

        self.tax_entries[year] = data
        self._save_single_tax_entry(year)
        self._calculate_all_taxes()

    def _calculate_federal_tax(self, taxable_income: float, filing_status: str, year: int) -> float:
        """Calculate federal income tax using year-specific brackets"""
        brackets = get_federal_brackets(year, filing_status)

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

    def _calculate_state_tax(self, taxable_income: float, state: str) -> float:
        """Calculate state income tax"""
        if state not in STATE_TAX_RATES or not state:
            return 0

        flat_rate, brackets = STATE_TAX_RATES[state]

        if flat_rate is not None:
            return taxable_income * flat_rate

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

    def _calculate_city_tax(self, taxable_income: float, state: str, city: str) -> float:
        """Calculate city/local income tax"""
        if not state or not city:
            return 0

        if state not in CITY_TAX_RATES:
            return 0

        city_rates = CITY_TAX_RATES[state]
        if city not in city_rates:
            return 0

        flat_rate, brackets = city_rates[city]

        if flat_rate is not None:
            return taxable_income * flat_rate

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

    def _calculate_fica(self, gross_income: float, filing_status: str, year: int) -> tuple:
        """Calculate Social Security and Medicare taxes using year-specific wage base"""
        # Social Security (use year-specific wage base)
        ss_wage_base = get_ss_wage_base(year)
        ss_taxable = min(gross_income, ss_wage_base)
        social_security = ss_taxable * SOCIAL_SECURITY_RATE

        # Medicare
        medicare = gross_income * MEDICARE_RATE
        threshold = MEDICARE_ADDITIONAL_THRESHOLD.get(filing_status, 200000)
        if gross_income > threshold:
            medicare += (gross_income - threshold) * MEDICARE_ADDITIONAL_RATE

        return social_security, medicare

    def _calculate_bonus_federal_tax(self, bonus: float) -> float:
        """Calculate federal tax on bonus using supplemental wage tax rates.

        IRS supplemental wage tax rates:
        - 22% for supplemental wages up to $1,000,000
        - 37% for supplemental wages over $1,000,000
        """
        if bonus <= 0:
            return 0

        if bonus <= 1000000:
            return bonus * 0.22
        else:
            # 22% on first $1M, 37% on excess
            return (1000000 * 0.22) + ((bonus - 1000000) * 0.37)

    def _calculate_child_tax_credit(self, agi: float, dependents: int, filing_status: str, year: int) -> float:
        """Calculate Child Tax Credit using year-specific amount"""
        if dependents <= 0:
            return 0

        credit_per_child = get_child_tax_credit(year)
        credit = dependents * credit_per_child
        phase_out_threshold = CHILD_TAX_CREDIT_PHASE_OUT.get(filing_status, 200000)

        if agi > phase_out_threshold:
            # Phase out $50 per $1,000 over threshold
            reduction = ((agi - phase_out_threshold) // 1000) * 50
            credit = max(0, credit - reduction)

        return credit

    def _calculate_taxes_for_year(self, data: dict, year: int) -> dict:
        """Calculate all taxes for a year's data using year-specific tax brackets and deductions"""
        salary = data['salary']
        bonus = data.get('bonus', 0)
        other_income = data['other_income']
        gross_income = salary + bonus + other_income
        filing_status = data['filing_status']
        state = data['state']
        city = data.get('city', '')
        dependents = data['dependents']

        # Pre-tax deductions (reduces gross for AGI calculation)
        pretax_deductions = (
            data['retirement_contrib'] +
            data['hsa_contrib'] +
            data['ira_contrib'] +
            data['other_pretax']
        )

        # Adjusted Gross Income
        agi = gross_income - pretax_deductions

        # Tax deductions (standard or itemized)
        if data['deduction_type'] == 'itemized':
            # Medical expenses only deductible above 7.5% of AGI
            medical_deduction = max(0, data['medical'] - (agi * 0.075))
            deduction = (
                data['mortgage_interest'] +
                data['salt'] +
                data['charitable'] +
                medical_deduction +
                data['other_itemized']
            )
        else:
            # Use year-specific standard deduction
            deduction = get_standard_deduction(year, filing_status)

        # Taxable income (excluding bonus for bracket calculation)
        regular_taxable_income = max(0, agi - bonus - deduction)

        # Total taxable income (for state tax and reporting)
        total_taxable_income = max(0, agi - deduction)

        # Calculate federal taxes
        # Regular income taxed using brackets
        federal_tax_regular = self._calculate_federal_tax(regular_taxable_income, filing_status, year)

        # Bonus taxed at federal supplemental wage rate (22% up to $1M, 37% above)
        federal_tax_bonus = self._calculate_bonus_federal_tax(bonus)

        federal_tax = federal_tax_regular + federal_tax_bonus

        # State tax on total taxable income (most states tax bonuses at regular rates)
        state_tax = self._calculate_state_tax(total_taxable_income, state)

        # City/local tax on total taxable income
        city_tax = self._calculate_city_tax(total_taxable_income, state, city)

        # FICA applies to all earned income including bonus
        social_security, medicare = self._calculate_fica(gross_income, filing_status, year)
        fica = social_security + medicare

        # Tax credits (using year-specific child tax credit)
        child_credit = self._calculate_child_tax_credit(agi, dependents, filing_status, year)
        total_credits = child_credit + data['other_credits']

        # Federal tax after credits (can't go below 0)
        federal_tax_after_credits = max(0, federal_tax - total_credits)

        # Total tax
        total_tax = federal_tax_after_credits + state_tax + city_tax + fica

        # Take home
        take_home = gross_income - total_tax - pretax_deductions

        return {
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
            'effective_rate': (total_tax / gross_income * 100) if gross_income > 0 else 0
        }

    def _calculate_all_taxes(self):
        """Calculate taxes for all years and update display"""
        # Clear existing items
        for item in self.tax_tree.get_children():
            self.tax_tree.delete(item)

        if not self.tax_entries:
            self._clear_charts()
            return

        # Calculate and display for each year
        for year in sorted(self.tax_entries.keys(), reverse=True):
            data = self.tax_entries[year]
            result = self._calculate_taxes_for_year(data, year)

            self.tax_tree.insert('', 'end', values=(
                year,
                f"${result['gross_income']:,.0f}",
                f"${result['taxable_income']:,.0f}",
                f"${result['federal_tax']:,.0f}",
                f"${result['state_tax']:,.0f}",
                f"${result['city_tax']:,.0f}",
                f"${result['fica']:,.0f}",
                f"${result['total_tax']:,.0f}",
                f"{result['effective_rate']:.1f}%",
                f"${result['take_home']:,.0f}"
            ))

        # Select first row
        children = self.tax_tree.get_children()
        if children:
            self.tax_tree.selection_set(children[0])
            self._update_charts_and_summary()

    def _on_table_select(self, event=None):
        """Handle table row selection"""
        self._update_charts_and_summary()

    def _update_charts_and_summary(self):
        """Update charts and summary for selected year"""
        selection = self.tax_tree.selection()
        if not selection:
            return

        item = self.tax_tree.item(selection[0])
        values = item['values']
        year = values[0]

        if year not in self.tax_entries:
            return

        data = self.tax_entries[year]
        result = self._calculate_taxes_for_year(data, year)

        # Update summary
        self.summary_labels['gross'].config(text=f"${result['gross_income']:,.0f}", foreground='#4cc9f0')
        self.summary_labels['agi'].config(text=f"${result['agi']:,.0f}", foreground='#90e0ef')
        self.summary_labels['taxable'].config(text=f"${result['taxable_income']:,.0f}", foreground='#caf0f8')
        self.summary_labels['total_tax'].config(text=f"${result['total_tax']:,.0f}", foreground='#e63946')
        self.summary_labels['credits'].config(text=f"${result['credits']:,.0f}", foreground='#2a9d8f')
        self.summary_labels['take_home'].config(text=f"${result['take_home']:,.0f}", foreground='#4361ee')

        # Update charts
        self._update_charts(year, data, result)

    def _update_charts(self, year: int, data: dict, result: dict):
        """Update pie charts for tax breakdown and income allocation"""
        self.ax_pie.clear()
        self.ax_income.clear()
        self.ax_pie.set_facecolor("#1e1e1e")
        self.ax_income.set_facecolor("#1e1e1e")

        # Pie chart 1 - Tax breakdown
        tax_components = [
            result['federal_tax'],
            result['state_tax'],
            result['city_tax'],
            result['social_security'],
            result['medicare']
        ]
        tax_labels = ['Federal', 'State', 'City', 'Social Security', 'Medicare']
        colors = ['#e63946', '#f4a261', '#e9c46a', '#2a9d8f', '#264653']

        # Filter out zero values
        non_zero = [(l, v, c) for l, v, c in zip(tax_labels, tax_components, colors) if v > 0]
        if non_zero:
            labels, values_pie, colors_pie = zip(*non_zero)
            self.ax_pie.pie(
                values_pie,
                labels=labels,
                colors=colors_pie,
                autopct=lambda pct: f'${pct/100*sum(values_pie):,.0f}\n({pct:.1f}%)',
                startangle=90,
                textprops={'color': 'white', 'fontsize': 8}
            )
            self.ax_pie.set_title(f'{year} Tax Breakdown', color='white', fontsize=11, fontweight='bold')
        else:
            self.ax_pie.text(0.5, 0.5, "No taxes", ha='center', va='center', fontsize=10, color='wheat')

        # Pie chart 2 - Income allocation (where gross income goes)
        income_components = []
        income_labels = []
        income_colors = []

        # Pre-tax deductions
        if data.get('retirement_contrib', 0) > 0:
            income_components.append(data['retirement_contrib'])
            income_labels.append('401k/403b')
            income_colors.append('#9b59b6')
        if data.get('hsa_contrib', 0) > 0:
            income_components.append(data['hsa_contrib'])
            income_labels.append('HSA')
            income_colors.append('#8e44ad')
        if data.get('ira_contrib', 0) > 0:
            income_components.append(data['ira_contrib'])
            income_labels.append('IRA')
            income_colors.append('#a569bd')
        if data.get('other_pretax', 0) > 0:
            income_components.append(data['other_pretax'])
            income_labels.append('Other Pre-Tax')
            income_colors.append('#bb8fce')

        # Taxes
        if result['federal_tax'] > 0:
            income_components.append(result['federal_tax'])
            income_labels.append('Federal Tax')
            income_colors.append('#e63946')
        if result['state_tax'] > 0:
            income_components.append(result['state_tax'])
            income_labels.append('State Tax')
            income_colors.append('#f4a261')
        if result['city_tax'] > 0:
            income_components.append(result['city_tax'])
            income_labels.append('City Tax')
            income_colors.append('#e9c46a')
        if result['social_security'] > 0:
            income_components.append(result['social_security'])
            income_labels.append('Soc. Security')
            income_colors.append('#2a9d8f')
        if result['medicare'] > 0:
            income_components.append(result['medicare'])
            income_labels.append('Medicare')
            income_colors.append('#264653')

        # Take home
        if result['take_home'] > 0:
            income_components.append(result['take_home'])
            income_labels.append('Take Home')
            income_colors.append('#4361ee')

        if income_components:
            self.ax_income.pie(
                income_components,
                labels=income_labels,
                colors=income_colors,
                autopct=lambda pct: f'${pct/100*sum(income_components):,.0f}\n({pct:.1f}%)',
                startangle=90,
                textprops={'color': 'white', 'fontsize': 8}
            )
            self.ax_income.set_title(f'{year} Income Allocation', color='white', fontsize=11, fontweight='bold')
        else:
            self.ax_income.text(0.5, 0.5, "No income data", ha='center', va='center', fontsize=10, color='wheat')

        self.fig.tight_layout()
        self.canvas.draw()

    def _clear_charts(self):
        """Clear the charts"""
        self.ax_pie.clear()
        self.ax_income.clear()
        self.ax_pie.set_facecolor("#1e1e1e")
        self.ax_income.set_facecolor("#1e1e1e")
        self.ax_pie.text(0.5, 0.5, "Add tax data to see breakdown",
                        ha='center', va='center', fontsize=10, color='wheat',
                        transform=self.ax_pie.transAxes)
        self.canvas.draw()

        for key in self.summary_labels:
            self.summary_labels[key].config(text="$0")

    def _save_tax_data(self):
        """Save all tax data to database"""
        try:
            for year, data in self.tax_entries.items():
                self.data_manager.save_tax_entry(year, data)
        except Exception as e:
            self.logger.error(f"Error saving tax data: {e}")

    def _save_single_tax_entry(self, year: int):
        """Save a single tax entry to database"""
        try:
            if year in self.tax_entries:
                self.data_manager.save_tax_entry(year, self.tax_entries[year])
        except Exception as e:
            self.logger.error(f"Error saving tax entry for year {year}: {e}")

    def _load_tax_data(self):
        """Load tax data from database"""
        try:
            self.tax_entries = self.data_manager.get_all_tax_data()
        except Exception as e:
            self.logger.error(f"Error loading tax data: {e}")
            self.tax_entries = {}

    def _export_to_csv(self):
        """Export tax data to CSV file"""
        if not self.tax_entries:
            messagebox.showinfo("No Data", "There is no tax data to export.")
            return

        filename = filedialog.asksaveasfilename(
            title="Export Tax Data to CSV",
            defaultextension=".csv",
            initialfile=f"tax_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if not filename:
            return

        try:
            # Define CSV fields
            fields = [
                'year', 'salary', 'bonus', 'other_income', 'filing_status', 'state', 'city', 'dependents',
                'retirement_contrib', 'hsa_contrib', 'ira_contrib', 'other_pretax',
                'deduction_type', 'mortgage_interest', 'salt', 'charitable', 'medical',
                'other_itemized', 'other_credits'
            ]

            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()

                for year in sorted(self.tax_entries.keys()):
                    data = self.tax_entries[year]
                    row = {'year': year}
                    for field in fields[1:]:  # Skip 'year' as we already added it
                        row[field] = data.get(field, 0 if field not in ['filing_status', 'state', 'deduction_type'] else '')
                    writer.writerow(row)

            messagebox.showinfo("Export Successful",
                              f"Tax data exported to:\n{filename}\n\n{len(self.tax_entries)} year(s) exported.")
        except Exception as e:
            self.logger.error(f"Error exporting tax data: {e}")
            messagebox.showerror("Export Error", f"Failed to export tax data:\n{str(e)}")

    def _import_from_csv(self):
        """Import tax data from CSV file"""
        filename = filedialog.askopenfilename(
            title="Import Tax Data from CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if not filename:
            return

        try:
            imported_count = 0
            updated_count = 0

            with open(filename, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)

                for row in reader:
                    try:
                        year = int(row.get('year', 0))
                        if year <= 0:
                            continue

                        # Check if year exists
                        is_update = year in self.tax_entries

                        # Build data entry
                        data = {
                            'salary': float(row.get('salary', 0) or 0),
                            'bonus': float(row.get('bonus', 0) or 0),
                            'other_income': float(row.get('other_income', 0) or 0),
                            'filing_status': row.get('filing_status', 'Single') or 'Single',
                            'state': row.get('state', '') or '',
                            'city': row.get('city', '') or '',
                            'dependents': int(float(row.get('dependents', 0) or 0)),
                            'retirement_contrib': float(row.get('retirement_contrib', 0) or 0),
                            'hsa_contrib': float(row.get('hsa_contrib', 0) or 0),
                            'ira_contrib': float(row.get('ira_contrib', 0) or 0),
                            'other_pretax': float(row.get('other_pretax', 0) or 0),
                            'deduction_type': row.get('deduction_type', 'standard') or 'standard',
                            'mortgage_interest': float(row.get('mortgage_interest', 0) or 0),
                            'salt': float(row.get('salt', 0) or 0),
                            'charitable': float(row.get('charitable', 0) or 0),
                            'medical': float(row.get('medical', 0) or 0),
                            'other_itemized': float(row.get('other_itemized', 0) or 0),
                            'other_credits': float(row.get('other_credits', 0) or 0)
                        }

                        self.tax_entries[year] = data

                        if is_update:
                            updated_count += 1
                        else:
                            imported_count += 1

                    except (ValueError, KeyError) as e:
                        self.logger.warning(f"Skipping invalid row: {row} - {e}")
                        continue

            if imported_count > 0 or updated_count > 0:
                self._save_tax_data()
                self._calculate_all_taxes()

                message = f"Import complete!\n\n"
                if imported_count > 0:
                    message += f"New years imported: {imported_count}\n"
                if updated_count > 0:
                    message += f"Existing years updated: {updated_count}"
                messagebox.showinfo("Import Successful", message)
            else:
                messagebox.showwarning("No Data Imported", "No valid tax data found in the CSV file.")

        except Exception as e:
            self.logger.error(f"Error importing tax data: {e}")
            messagebox.showerror("Import Error", f"Failed to import tax data:\n{str(e)}")

    def update_display(self):
        """Refresh the display (called from dashboard)"""
        self._calculate_all_taxes()
