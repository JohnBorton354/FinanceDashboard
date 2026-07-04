"""
Cost of Living Tab
Compares cost of living between cities including taxes, rent, food, transportation, etc.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import ttkbootstrap as tb
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import threading
import json
import requests
from typing import Callable, Dict, Optional
from datetime import datetime

from Logger import Logger
from scaling import FontSizes, get_scaled_font
from tabs.taxes.taxes_tab import STATE_TAX_RATES, US_STATES

# Import API keys (optional - will use fallback data if not configured)
try:
    from api_keys import RAPIDAPI_KEY, RAPIDAPI_HOST
except ImportError:
    RAPIDAPI_KEY = ""
    RAPIDAPI_HOST = "cost-of-living-and-prices.p.rapidapi.com"

# Cache for API rent data to avoid repeated calls
_rent_api_cache: Dict[str, Dict] = {}


# Average monthly costs for major US cities (in dollars) - ALPHABETICALLY SORTED
# rent = fallback 1BR apartment cost (median rent fetched from API when available)
# groceries = monthly food cost per person
# transportation = monthly transit/gas/insurance
# healthcare = monthly insurance + out of pocket
# utilities = electric, gas, water, internet combined
CITY_AVG_COSTS = {
    # Format: "City, State": {monthly costs in dollars}
    # Alabama
    "Birmingham, Alabama": {"rent": 1150, "groceries": 340, "transportation": 340, "healthcare": 400, "utilities": 155},
    "Huntsville, Alabama": {"rent": 1200, "groceries": 335, "transportation": 330, "healthcare": 395, "utilities": 150},
    "Mobile, Alabama": {"rent": 1050, "groceries": 330, "transportation": 335, "healthcare": 390, "utilities": 160},
    "Montgomery, Alabama": {"rent": 1000, "groceries": 325, "transportation": 330, "healthcare": 385, "utilities": 155},
    # Alaska
    "Anchorage, Alaska": {"rent": 1400, "groceries": 450, "transportation": 350, "healthcare": 550, "utilities": 220},
    "Fairbanks, Alaska": {"rent": 1300, "groceries": 480, "transportation": 360, "healthcare": 560, "utilities": 250},
    "Juneau, Alaska": {"rent": 1500, "groceries": 500, "transportation": 340, "healthcare": 570, "utilities": 230},
    # Arizona
    "Mesa, Arizona": {"rent": 1400, "groceries": 355, "transportation": 315, "healthcare": 425, "utilities": 175},
    "Phoenix, Arizona": {"rent": 1450, "groceries": 360, "transportation": 320, "healthcare": 430, "utilities": 180},
    "Scottsdale, Arizona": {"rent": 1800, "groceries": 380, "transportation": 330, "healthcare": 450, "utilities": 185},
    "Tucson, Arizona": {"rent": 1100, "groceries": 350, "transportation": 300, "healthcare": 400, "utilities": 155},
    # Arkansas
    "Fayetteville, Arkansas": {"rent": 1050, "groceries": 320, "transportation": 310, "healthcare": 380, "utilities": 135},
    "Fort Smith, Arkansas": {"rent": 900, "groceries": 310, "transportation": 305, "healthcare": 370, "utilities": 130},
    "Little Rock, Arkansas": {"rent": 1000, "groceries": 330, "transportation": 320, "healthcare": 390, "utilities": 140},
    # California
    "Bakersfield, California": {"rent": 1250, "groceries": 370, "transportation": 345, "healthcare": 435, "utilities": 160},
    "Fresno, California": {"rent": 1350, "groceries": 380, "transportation": 340, "healthcare": 440, "utilities": 165},
    "Irvine, California": {"rent": 2800, "groceries": 420, "transportation": 360, "healthcare": 500, "utilities": 165},
    "Long Beach, California": {"rent": 2200, "groceries": 395, "transportation": 340, "healthcare": 475, "utilities": 155},
    "Los Angeles, California": {"rent": 2600, "groceries": 400, "transportation": 350, "healthcare": 480, "utilities": 150},
    "Oakland, California": {"rent": 2400, "groceries": 410, "transportation": 140, "healthcare": 490, "utilities": 155},
    "Riverside, California": {"rent": 1700, "groceries": 385, "transportation": 365, "healthcare": 445, "utilities": 175},
    "Sacramento, California": {"rent": 1750, "groceries": 390, "transportation": 350, "healthcare": 460, "utilities": 160},
    "San Bernardino, California": {"rent": 1600, "groceries": 380, "transportation": 360, "healthcare": 440, "utilities": 170},
    "San Diego, California": {"rent": 2400, "groceries": 400, "transportation": 340, "healthcare": 490, "utilities": 160},
    "San Francisco, California": {"rent": 3800, "groceries": 480, "transportation": 140, "healthcare": 550, "utilities": 170},
    "San Jose, California": {"rent": 3200, "groceries": 450, "transportation": 350, "healthcare": 520, "utilities": 180},
    # Colorado
    "Aurora, Colorado": {"rent": 1600, "groceries": 365, "transportation": 335, "healthcare": 455, "utilities": 135},
    "Colorado Springs, Colorado": {"rent": 1550, "groceries": 360, "transportation": 330, "healthcare": 450, "utilities": 130},
    "Denver, Colorado": {"rent": 1900, "groceries": 380, "transportation": 320, "healthcare": 470, "utilities": 140},
    "Fort Collins, Colorado": {"rent": 1650, "groceries": 370, "transportation": 325, "healthcare": 460, "utilities": 132},
    # Connecticut
    "Bridgeport, Connecticut": {"rent": 1600, "groceries": 400, "transportation": 130, "healthcare": 480, "utilities": 190},
    "Hartford, Connecticut": {"rent": 1450, "groceries": 390, "transportation": 120, "healthcare": 470, "utilities": 185},
    "New Haven, Connecticut": {"rent": 1550, "groceries": 395, "transportation": 115, "healthcare": 475, "utilities": 188},
    "Stamford, Connecticut": {"rent": 2400, "groceries": 430, "transportation": 140, "healthcare": 510, "utilities": 200},
    # Delaware
    "Dover, Delaware": {"rent": 1200, "groceries": 360, "transportation": 320, "healthcare": 430, "utilities": 155},
    "Wilmington, Delaware": {"rent": 1400, "groceries": 375, "transportation": 130, "healthcare": 450, "utilities": 165},
    # District of Columbia
    "Washington, District of Columbia": {"rent": 2400, "groceries": 410, "transportation": 120, "healthcare": 480, "utilities": 165},
    # Florida
    "Fort Lauderdale, Florida": {"rent": 2100, "groceries": 390, "transportation": 355, "healthcare": 460, "utilities": 168},
    "Jacksonville, Florida": {"rent": 1400, "groceries": 370, "transportation": 360, "healthcare": 420, "utilities": 170},
    "Miami, Florida": {"rent": 2200, "groceries": 400, "transportation": 350, "healthcare": 470, "utilities": 170},
    "Orlando, Florida": {"rent": 1700, "groceries": 370, "transportation": 350, "healthcare": 430, "utilities": 165},
    "St. Petersburg, Florida": {"rent": 1600, "groceries": 365, "transportation": 345, "healthcare": 425, "utilities": 163},
    "Tampa, Florida": {"rent": 1650, "groceries": 370, "transportation": 350, "healthcare": 430, "utilities": 165},
    "West Palm Beach, Florida": {"rent": 1900, "groceries": 385, "transportation": 355, "healthcare": 455, "utilities": 170},
    # Georgia
    "Atlanta, Georgia": {"rent": 1700, "groceries": 370, "transportation": 350, "healthcare": 450, "utilities": 150},
    "Augusta, Georgia": {"rent": 1100, "groceries": 340, "transportation": 330, "healthcare": 400, "utilities": 145},
    "Columbus, Georgia": {"rent": 1050, "groceries": 335, "transportation": 325, "healthcare": 395, "utilities": 142},
    "Savannah, Georgia": {"rent": 1450, "groceries": 360, "transportation": 340, "healthcare": 430, "utilities": 155},
    # Hawaii
    "Hilo, Hawaii": {"rent": 1800, "groceries": 500, "transportation": 340, "healthcare": 480, "utilities": 250},
    "Honolulu, Hawaii": {"rent": 2500, "groceries": 550, "transportation": 350, "healthcare": 500, "utilities": 280},
    # Idaho
    "Boise, Idaho": {"rent": 1450, "groceries": 360, "transportation": 320, "healthcare": 420, "utilities": 130},
    "Idaho Falls, Idaho": {"rent": 1150, "groceries": 345, "transportation": 310, "healthcare": 400, "utilities": 125},
    "Nampa, Idaho": {"rent": 1350, "groceries": 355, "transportation": 315, "healthcare": 415, "utilities": 128},
    # Illinois
    "Aurora, Illinois": {"rent": 1500, "groceries": 365, "transportation": 340, "healthcare": 440, "utilities": 145},
    "Chicago, Illinois": {"rent": 1850, "groceries": 380, "transportation": 120, "healthcare": 450, "utilities": 140},
    "Naperville, Illinois": {"rent": 1900, "groceries": 375, "transportation": 370, "healthcare": 455, "utilities": 148},
    "Rockford, Illinois": {"rent": 1000, "groceries": 340, "transportation": 320, "healthcare": 400, "utilities": 135},
    "Springfield, Illinois": {"rent": 950, "groceries": 335, "transportation": 315, "healthcare": 395, "utilities": 132},
    # Indiana
    "Evansville, Indiana": {"rent": 950, "groceries": 330, "transportation": 320, "healthcare": 395, "utilities": 130},
    "Fort Wayne, Indiana": {"rent": 1000, "groceries": 335, "transportation": 325, "healthcare": 400, "utilities": 132},
    "Indianapolis, Indiana": {"rent": 1150, "groceries": 340, "transportation": 330, "healthcare": 410, "utilities": 135},
    "South Bend, Indiana": {"rent": 950, "groceries": 330, "transportation": 320, "healthcare": 395, "utilities": 128},
    # Iowa
    "Cedar Rapids, Iowa": {"rent": 1000, "groceries": 335, "transportation": 310, "healthcare": 400, "utilities": 130},
    "Davenport, Iowa": {"rent": 950, "groceries": 330, "transportation": 305, "healthcare": 395, "utilities": 128},
    "Des Moines, Iowa": {"rent": 1100, "groceries": 345, "transportation": 320, "healthcare": 410, "utilities": 135},
    # Kansas
    "Kansas City, Kansas": {"rent": 1100, "groceries": 340, "transportation": 325, "healthcare": 410, "utilities": 150},
    "Overland Park, Kansas": {"rent": 1300, "groceries": 355, "transportation": 340, "healthcare": 425, "utilities": 155},
    "Topeka, Kansas": {"rent": 950, "groceries": 330, "transportation": 310, "healthcare": 390, "utilities": 145},
    "Wichita, Kansas": {"rent": 1000, "groceries": 335, "transportation": 320, "healthcare": 400, "utilities": 148},
    # Kentucky
    "Lexington, Kentucky": {"rent": 1150, "groceries": 345, "transportation": 335, "healthcare": 400, "utilities": 148},
    "Louisville, Kentucky": {"rent": 1100, "groceries": 340, "transportation": 330, "healthcare": 390, "utilities": 145},
    # Louisiana
    "Baton Rouge, Louisiana": {"rent": 1150, "groceries": 350, "transportation": 335, "healthcare": 400, "utilities": 155},
    "New Orleans, Louisiana": {"rent": 1350, "groceries": 360, "transportation": 340, "healthcare": 410, "utilities": 150},
    "Shreveport, Louisiana": {"rent": 1000, "groceries": 335, "transportation": 325, "healthcare": 385, "utilities": 148},
    # Maine
    "Bangor, Maine": {"rent": 1100, "groceries": 370, "transportation": 320, "healthcare": 440, "utilities": 175},
    "Portland, Maine": {"rent": 1650, "groceries": 400, "transportation": 130, "healthcare": 470, "utilities": 185},
    # Maryland
    "Annapolis, Maryland": {"rent": 1750, "groceries": 390, "transportation": 340, "healthcare": 455, "utilities": 175},
    "Baltimore, Maryland": {"rent": 1600, "groceries": 380, "transportation": 110, "healthcare": 440, "utilities": 170},
    "Frederick, Maryland": {"rent": 1550, "groceries": 375, "transportation": 350, "healthcare": 445, "utilities": 168},
    # Massachusetts
    "Boston, Massachusetts": {"rent": 2800, "groceries": 420, "transportation": 100, "healthcare": 520, "utilities": 200},
    "Cambridge, Massachusetts": {"rent": 3000, "groceries": 430, "transportation": 100, "healthcare": 530, "utilities": 205},
    "Springfield, Massachusetts": {"rent": 1350, "groceries": 370, "transportation": 130, "healthcare": 450, "utilities": 180},
    "Worcester, Massachusetts": {"rent": 1600, "groceries": 385, "transportation": 140, "healthcare": 470, "utilities": 185},
    # Michigan
    "Ann Arbor, Michigan": {"rent": 1500, "groceries": 370, "transportation": 330, "healthcare": 430, "utilities": 155},
    "Detroit, Michigan": {"rent": 1100, "groceries": 340, "transportation": 350, "healthcare": 400, "utilities": 150},
    "Grand Rapids, Michigan": {"rent": 1250, "groceries": 355, "transportation": 325, "healthcare": 415, "utilities": 148},
    "Lansing, Michigan": {"rent": 1100, "groceries": 345, "transportation": 320, "healthcare": 405, "utilities": 145},
    # Minnesota
    "Duluth, Minnesota": {"rent": 1100, "groceries": 355, "transportation": 320, "healthcare": 430, "utilities": 155},
    "Minneapolis, Minnesota": {"rent": 1500, "groceries": 370, "transportation": 110, "healthcare": 450, "utilities": 145},
    "Rochester, Minnesota": {"rent": 1200, "groceries": 360, "transportation": 315, "healthcare": 440, "utilities": 148},
    "St. Paul, Minnesota": {"rent": 1400, "groceries": 365, "transportation": 110, "healthcare": 445, "utilities": 143},
    # Mississippi
    "Biloxi, Mississippi": {"rent": 1050, "groceries": 330, "transportation": 325, "healthcare": 380, "utilities": 155},
    "Gulfport, Mississippi": {"rent": 1000, "groceries": 325, "transportation": 320, "healthcare": 375, "utilities": 150},
    "Jackson, Mississippi": {"rent": 1000, "groceries": 330, "transportation": 330, "healthcare": 385, "utilities": 145},
    # Missouri
    "Kansas City, Missouri": {"rent": 1200, "groceries": 350, "transportation": 330, "healthcare": 420, "utilities": 155},
    "Springfield, Missouri": {"rent": 950, "groceries": 330, "transportation": 315, "healthcare": 390, "utilities": 140},
    "St. Louis, Missouri": {"rent": 1100, "groceries": 350, "transportation": 330, "healthcare": 400, "utilities": 155},
    # Montana
    "Billings, Montana": {"rent": 1150, "groceries": 365, "transportation": 320, "healthcare": 420, "utilities": 135},
    "Bozeman, Montana": {"rent": 1700, "groceries": 400, "transportation": 330, "healthcare": 450, "utilities": 140},
    "Missoula, Montana": {"rent": 1400, "groceries": 385, "transportation": 325, "healthcare": 440, "utilities": 138},
    # Nebraska
    "Lincoln, Nebraska": {"rent": 1050, "groceries": 340, "transportation": 315, "healthcare": 415, "utilities": 138},
    "Omaha, Nebraska": {"rent": 1100, "groceries": 340, "transportation": 320, "healthcare": 420, "utilities": 140},
    # Nevada
    "Henderson, Nevada": {"rent": 1600, "groceries": 385, "transportation": 335, "healthcare": 445, "utilities": 162},
    "Las Vegas, Nevada": {"rent": 1500, "groceries": 380, "transportation": 330, "healthcare": 440, "utilities": 160},
    "Reno, Nevada": {"rent": 1550, "groceries": 390, "transportation": 340, "healthcare": 450, "utilities": 155},
    # New Hampshire
    "Concord, New Hampshire": {"rent": 1400, "groceries": 380, "transportation": 330, "healthcare": 450, "utilities": 180},
    "Manchester, New Hampshire": {"rent": 1550, "groceries": 390, "transportation": 340, "healthcare": 460, "utilities": 185},
    "Nashua, New Hampshire": {"rent": 1650, "groceries": 395, "transportation": 345, "healthcare": 465, "utilities": 188},
    # New Jersey
    "Jersey City, New Jersey": {"rent": 2600, "groceries": 420, "transportation": 130, "healthcare": 500, "utilities": 175},
    "Newark, New Jersey": {"rent": 1700, "groceries": 390, "transportation": 125, "healthcare": 470, "utilities": 170},
    "Paterson, New Jersey": {"rent": 1500, "groceries": 375, "transportation": 130, "healthcare": 455, "utilities": 165},
    "Trenton, New Jersey": {"rent": 1350, "groceries": 365, "transportation": 135, "healthcare": 445, "utilities": 160},
    # New Mexico
    "Albuquerque, New Mexico": {"rent": 1150, "groceries": 350, "transportation": 310, "healthcare": 410, "utilities": 145},
    "Las Cruces, New Mexico": {"rent": 1000, "groceries": 340, "transportation": 300, "healthcare": 395, "utilities": 140},
    "Santa Fe, New Mexico": {"rent": 1500, "groceries": 380, "transportation": 320, "healthcare": 440, "utilities": 150},
    # New York
    "Albany, New York": {"rent": 1350, "groceries": 375, "transportation": 120, "healthcare": 450, "utilities": 175},
    "Buffalo, New York": {"rent": 1200, "groceries": 360, "transportation": 115, "healthcare": 430, "utilities": 170},
    "New York, New York": {"rent": 3500, "groceries": 450, "transportation": 130, "healthcare": 550, "utilities": 180},
    "Rochester, New York": {"rent": 1150, "groceries": 355, "transportation": 120, "healthcare": 425, "utilities": 168},
    "Syracuse, New York": {"rent": 1100, "groceries": 350, "transportation": 118, "healthcare": 420, "utilities": 165},
    # North Carolina
    "Asheville, North Carolina": {"rent": 1500, "groceries": 365, "transportation": 335, "healthcare": 435, "utilities": 148},
    "Charlotte, North Carolina": {"rent": 1550, "groceries": 360, "transportation": 350, "healthcare": 450, "utilities": 145},
    "Durham, North Carolina": {"rent": 1500, "groceries": 355, "transportation": 335, "healthcare": 435, "utilities": 142},
    "Greensboro, North Carolina": {"rent": 1200, "groceries": 345, "transportation": 330, "healthcare": 420, "utilities": 140},
    "Raleigh, North Carolina": {"rent": 1550, "groceries": 360, "transportation": 340, "healthcare": 440, "utilities": 145},
    "Wilmington, North Carolina": {"rent": 1400, "groceries": 355, "transportation": 340, "healthcare": 430, "utilities": 150},
    # North Dakota
    "Bismarck, North Dakota": {"rent": 1000, "groceries": 350, "transportation": 310, "healthcare": 420, "utilities": 145},
    "Fargo, North Dakota": {"rent": 1050, "groceries": 355, "transportation": 315, "healthcare": 425, "utilities": 148},
    "Grand Forks, North Dakota": {"rent": 950, "groceries": 345, "transportation": 305, "healthcare": 415, "utilities": 142},
    # Ohio
    "Akron, Ohio": {"rent": 950, "groceries": 340, "transportation": 315, "healthcare": 395, "utilities": 140},
    "Cincinnati, Ohio": {"rent": 1200, "groceries": 355, "transportation": 325, "healthcare": 410, "utilities": 145},
    "Cleveland, Ohio": {"rent": 1050, "groceries": 350, "transportation": 320, "healthcare": 400, "utilities": 145},
    "Columbus, Ohio": {"rent": 1200, "groceries": 350, "transportation": 320, "healthcare": 400, "utilities": 130},
    "Dayton, Ohio": {"rent": 950, "groceries": 340, "transportation": 315, "healthcare": 395, "utilities": 138},
    "Toledo, Ohio": {"rent": 900, "groceries": 335, "transportation": 310, "healthcare": 390, "utilities": 135},
    # Oklahoma
    "Norman, Oklahoma": {"rent": 1050, "groceries": 335, "transportation": 320, "healthcare": 395, "utilities": 148},
    "Oklahoma City, Oklahoma": {"rent": 1100, "groceries": 340, "transportation": 330, "healthcare": 400, "utilities": 150},
    "Tulsa, Oklahoma": {"rent": 1050, "groceries": 335, "transportation": 325, "healthcare": 395, "utilities": 148},
    # Oregon
    "Bend, Oregon": {"rent": 1900, "groceries": 410, "transportation": 340, "healthcare": 490, "utilities": 135},
    "Eugene, Oregon": {"rent": 1500, "groceries": 390, "transportation": 130, "healthcare": 470, "utilities": 128},
    "Portland, Oregon": {"rent": 1800, "groceries": 400, "transportation": 110, "healthcare": 480, "utilities": 130},
    "Salem, Oregon": {"rent": 1400, "groceries": 380, "transportation": 320, "healthcare": 460, "utilities": 125},
    # Pennsylvania
    "Allentown, Pennsylvania": {"rent": 1250, "groceries": 365, "transportation": 320, "healthcare": 430, "utilities": 155},
    "Harrisburg, Pennsylvania": {"rent": 1150, "groceries": 355, "transportation": 315, "healthcare": 420, "utilities": 152},
    "Philadelphia, Pennsylvania": {"rent": 1750, "groceries": 390, "transportation": 110, "healthcare": 460, "utilities": 160},
    "Pittsburgh, Pennsylvania": {"rent": 1300, "groceries": 360, "transportation": 110, "healthcare": 410, "utilities": 160},
    "Reading, Pennsylvania": {"rent": 1100, "groceries": 350, "transportation": 310, "healthcare": 410, "utilities": 150},
    # Rhode Island
    "Newport, Rhode Island": {"rent": 1800, "groceries": 400, "transportation": 130, "healthcare": 480, "utilities": 190},
    "Providence, Rhode Island": {"rent": 1650, "groceries": 390, "transportation": 115, "healthcare": 470, "utilities": 185},
    "Warwick, Rhode Island": {"rent": 1500, "groceries": 380, "transportation": 320, "healthcare": 460, "utilities": 182},
    # South Carolina
    "Charleston, South Carolina": {"rent": 1700, "groceries": 365, "transportation": 340, "healthcare": 440, "utilities": 155},
    "Columbia, South Carolina": {"rent": 1200, "groceries": 345, "transportation": 330, "healthcare": 410, "utilities": 148},
    "Greenville, South Carolina": {"rent": 1350, "groceries": 355, "transportation": 335, "healthcare": 425, "utilities": 150},
    "Myrtle Beach, South Carolina": {"rent": 1400, "groceries": 360, "transportation": 345, "healthcare": 430, "utilities": 158},
    # South Dakota
    "Aberdeen, South Dakota": {"rent": 850, "groceries": 335, "transportation": 300, "healthcare": 400, "utilities": 138},
    "Rapid City, South Dakota": {"rent": 1050, "groceries": 350, "transportation": 315, "healthcare": 420, "utilities": 145},
    "Sioux Falls, South Dakota": {"rent": 1100, "groceries": 345, "transportation": 310, "healthcare": 415, "utilities": 142},
    # Tennessee
    "Chattanooga, Tennessee": {"rent": 1300, "groceries": 345, "transportation": 335, "healthcare": 410, "utilities": 142},
    "Knoxville, Tennessee": {"rent": 1250, "groceries": 340, "transportation": 330, "healthcare": 400, "utilities": 140},
    "Memphis, Tennessee": {"rent": 1050, "groceries": 330, "transportation": 340, "healthcare": 380, "utilities": 140},
    "Nashville, Tennessee": {"rent": 1650, "groceries": 350, "transportation": 340, "healthcare": 420, "utilities": 145},
    # Texas
    "Austin, Texas": {"rent": 1600, "groceries": 350, "transportation": 340, "healthcare": 430, "utilities": 155},
    "Dallas, Texas": {"rent": 1500, "groceries": 360, "transportation": 370, "healthcare": 440, "utilities": 165},
    "El Paso, Texas": {"rent": 1050, "groceries": 330, "transportation": 310, "healthcare": 390, "utilities": 145},
    "Fort Worth, Texas": {"rent": 1400, "groceries": 355, "transportation": 365, "healthcare": 435, "utilities": 162},
    "Houston, Texas": {"rent": 1350, "groceries": 350, "transportation": 380, "healthcare": 420, "utilities": 160},
    "San Antonio, Texas": {"rent": 1200, "groceries": 340, "transportation": 350, "healthcare": 400, "utilities": 150},
    # Utah
    "Ogden, Utah": {"rent": 1300, "groceries": 350, "transportation": 320, "healthcare": 420, "utilities": 125},
    "Provo, Utah": {"rent": 1400, "groceries": 355, "transportation": 325, "healthcare": 425, "utilities": 128},
    "Salt Lake City, Utah": {"rent": 1550, "groceries": 360, "transportation": 330, "healthcare": 430, "utilities": 130},
    # Vermont
    "Burlington, Vermont": {"rent": 1700, "groceries": 400, "transportation": 130, "healthcare": 480, "utilities": 190},
    "Montpelier, Vermont": {"rent": 1400, "groceries": 385, "transportation": 320, "healthcare": 465, "utilities": 185},
    "Rutland, Vermont": {"rent": 1200, "groceries": 375, "transportation": 315, "healthcare": 455, "utilities": 180},
    # Virginia
    "Alexandria, Virginia": {"rent": 2200, "groceries": 400, "transportation": 130, "healthcare": 475, "utilities": 165},
    "Arlington, Virginia": {"rent": 2400, "groceries": 410, "transportation": 125, "healthcare": 485, "utilities": 170},
    "Norfolk, Virginia": {"rent": 1350, "groceries": 360, "transportation": 330, "healthcare": 430, "utilities": 155},
    "Richmond, Virginia": {"rent": 1450, "groceries": 365, "transportation": 340, "healthcare": 440, "utilities": 158},
    "Virginia Beach, Virginia": {"rent": 1500, "groceries": 370, "transportation": 345, "healthcare": 445, "utilities": 160},
    # Washington
    "Bellevue, Washington": {"rent": 2500, "groceries": 430, "transportation": 350, "healthcare": 510, "utilities": 150},
    "Seattle, Washington": {"rent": 2300, "groceries": 420, "transportation": 130, "healthcare": 500, "utilities": 145},
    "Spokane, Washington": {"rent": 1300, "groceries": 375, "transportation": 320, "healthcare": 450, "utilities": 135},
    "Tacoma, Washington": {"rent": 1650, "groceries": 390, "transportation": 140, "healthcare": 470, "utilities": 140},
    # West Virginia
    "Charleston, West Virginia": {"rent": 950, "groceries": 340, "transportation": 320, "healthcare": 400, "utilities": 150},
    "Huntington, West Virginia": {"rent": 850, "groceries": 330, "transportation": 310, "healthcare": 390, "utilities": 145},
    "Morgantown, West Virginia": {"rent": 1050, "groceries": 350, "transportation": 325, "healthcare": 410, "utilities": 152},
    # Wisconsin
    "Green Bay, Wisconsin": {"rent": 1050, "groceries": 350, "transportation": 315, "healthcare": 420, "utilities": 145},
    "Madison, Wisconsin": {"rent": 1450, "groceries": 375, "transportation": 110, "healthcare": 450, "utilities": 155},
    "Milwaukee, Wisconsin": {"rent": 1250, "groceries": 360, "transportation": 100, "healthcare": 430, "utilities": 150},
    # Wyoming
    "Casper, Wyoming": {"rent": 1000, "groceries": 360, "transportation": 320, "healthcare": 430, "utilities": 145},
    "Cheyenne, Wyoming": {"rent": 1100, "groceries": 365, "transportation": 325, "healthcare": 435, "utilities": 148},
    "Laramie, Wyoming": {"rent": 950, "groceries": 355, "transportation": 315, "healthcare": 425, "utilities": 142},
}

# National average monthly costs (baseline for comparison)
NATIONAL_AVG_COSTS = {"rent": 1500, "groceries": 370, "transportation": 320, "healthcare": 440, "utilities": 150}

# Borough/Area costs for major cities (monthly amounts)
# These override the city-level costs when a specific area is selected
CITY_AREA_COSTS = {
    "New York": {
        "Manhattan": {"rent": 4200, "groceries": 500, "transportation": 130, "healthcare": 580, "utilities": 200},
        "Brooklyn": {"rent": 3200, "groceries": 450, "transportation": 130, "healthcare": 550, "utilities": 175},
        "Queens": {"rent": 2400, "groceries": 420, "transportation": 130, "healthcare": 530, "utilities": 170},
        "Bronx": {"rent": 1800, "groceries": 400, "transportation": 130, "healthcare": 520, "utilities": 165},
        "Staten Island": {"rent": 2000, "groceries": 410, "transportation": 350, "healthcare": 530, "utilities": 170},
    },
    "Los Angeles": {
        "West LA / Santa Monica": {"rent": 3400, "groceries": 450, "transportation": 380, "healthcare": 500, "utilities": 160},
        "Hollywood": {"rent": 2800, "groceries": 420, "transportation": 350, "healthcare": 490, "utilities": 155},
        "Downtown LA": {"rent": 2600, "groceries": 400, "transportation": 200, "healthcare": 480, "utilities": 150},
        "Valley (Sherman Oaks)": {"rent": 2400, "groceries": 390, "transportation": 380, "healthcare": 470, "utilities": 160},
        "East LA": {"rent": 1800, "groceries": 360, "transportation": 350, "healthcare": 450, "utilities": 145},
    },
    "Chicago": {
        "Loop / River North": {"rent": 2600, "groceries": 420, "transportation": 120, "healthcare": 470, "utilities": 150},
        "Lincoln Park": {"rent": 2200, "groceries": 400, "transportation": 120, "healthcare": 460, "utilities": 145},
        "Wicker Park": {"rent": 2000, "groceries": 390, "transportation": 120, "healthcare": 455, "utilities": 140},
        "South Side": {"rent": 1300, "groceries": 350, "transportation": 130, "healthcare": 430, "utilities": 135},
        "Suburbs (Naperville)": {"rent": 1900, "groceries": 370, "transportation": 380, "healthcare": 450, "utilities": 150},
    },
    "San Francisco": {
        "Marina / Pacific Heights": {"rent": 4500, "groceries": 520, "transportation": 140, "healthcare": 580, "utilities": 180},
        "SOMA / Mission": {"rent": 3800, "groceries": 480, "transportation": 120, "healthcare": 560, "utilities": 170},
        "Sunset / Richmond": {"rent": 3200, "groceries": 450, "transportation": 130, "healthcare": 540, "utilities": 165},
        "Oakland": {"rent": 2600, "groceries": 420, "transportation": 150, "healthcare": 520, "utilities": 155},
        "South Bay (Palo Alto)": {"rent": 3600, "groceries": 470, "transportation": 380, "healthcare": 550, "utilities": 175},
    },
    "Seattle": {
        "Capitol Hill": {"rent": 2500, "groceries": 440, "transportation": 130, "healthcare": 510, "utilities": 150},
        "Downtown": {"rent": 2800, "groceries": 450, "transportation": 120, "healthcare": 520, "utilities": 155},
        "Ballard": {"rent": 2200, "groceries": 420, "transportation": 140, "healthcare": 500, "utilities": 145},
        "Bellevue": {"rent": 2700, "groceries": 440, "transportation": 350, "healthcare": 510, "utilities": 150},
        "South Seattle": {"rent": 1800, "groceries": 390, "transportation": 150, "healthcare": 480, "utilities": 140},
    },
    "Miami": {
        "Miami Beach": {"rent": 3000, "groceries": 450, "transportation": 350, "healthcare": 500, "utilities": 190},
        "Brickell / Downtown": {"rent": 2800, "groceries": 430, "transportation": 150, "healthcare": 490, "utilities": 180},
        "Coral Gables": {"rent": 2500, "groceries": 420, "transportation": 380, "healthcare": 480, "utilities": 175},
        "Little Havana": {"rent": 1600, "groceries": 360, "transportation": 320, "healthcare": 450, "utilities": 160},
        "Hialeah": {"rent": 1700, "groceries": 370, "transportation": 340, "healthcare": 455, "utilities": 165},
    },
    "Boston": {
        "Back Bay / Beacon Hill": {"rent": 3500, "groceries": 460, "transportation": 100, "healthcare": 550, "utilities": 220},
        "Cambridge": {"rent": 3200, "groceries": 450, "transportation": 100, "healthcare": 540, "utilities": 210},
        "South Boston": {"rent": 3000, "groceries": 430, "transportation": 100, "healthcare": 530, "utilities": 205},
        "Jamaica Plain": {"rent": 2400, "groceries": 400, "transportation": 110, "healthcare": 510, "utilities": 195},
        "Suburbs (Newton)": {"rent": 2800, "groceries": 420, "transportation": 350, "healthcare": 520, "utilities": 200},
    },
    "Washington": {
        "Georgetown / Dupont": {"rent": 3200, "groceries": 450, "transportation": 120, "healthcare": 510, "utilities": 180},
        "Capitol Hill": {"rent": 2800, "groceries": 430, "transportation": 110, "healthcare": 490, "utilities": 170},
        "Adams Morgan": {"rent": 2400, "groceries": 410, "transportation": 120, "healthcare": 480, "utilities": 165},
        "Navy Yard": {"rent": 2600, "groceries": 420, "transportation": 115, "healthcare": 485, "utilities": 168},
        "Arlington (VA)": {"rent": 2500, "groceries": 400, "transportation": 130, "healthcare": 475, "utilities": 160},
    },
    "Denver": {
        "LoDo / Downtown": {"rent": 2400, "groceries": 410, "transportation": 130, "healthcare": 490, "utilities": 145},
        "Cherry Creek": {"rent": 2600, "groceries": 420, "transportation": 340, "healthcare": 500, "utilities": 150},
        "Capitol Hill": {"rent": 1800, "groceries": 380, "transportation": 120, "healthcare": 470, "utilities": 138},
        "Highlands": {"rent": 2200, "groceries": 400, "transportation": 320, "healthcare": 480, "utilities": 142},
        "Aurora": {"rent": 1500, "groceries": 360, "transportation": 350, "healthcare": 450, "utilities": 135},
    },
    "Atlanta": {
        "Buckhead": {"rent": 2400, "groceries": 420, "transportation": 380, "healthcare": 480, "utilities": 160},
        "Midtown": {"rent": 2100, "groceries": 400, "transportation": 130, "healthcare": 470, "utilities": 155},
        "Downtown": {"rent": 1800, "groceries": 380, "transportation": 120, "healthcare": 460, "utilities": 150},
        "Decatur": {"rent": 1700, "groceries": 370, "transportation": 350, "healthcare": 455, "utilities": 148},
        "East Atlanta": {"rent": 1500, "groceries": 360, "transportation": 340, "healthcare": 445, "utilities": 145},
    },
}

# List of city names for autocomplete (sorted alphabetically)
KNOWN_CITIES = sorted(set(key.split(",")[0].strip() for key in CITY_AVG_COSTS.keys()))


class CostOfLivingTab:
    """Tab for comparing cost of living between cities"""

    def __init__(self, notebook: ttk.Notebook, data_manager, refresh_callback: Callable):
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()

        # Create main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Cost of Living")

        # Variables
        self.current_city_var = tk.StringVar()
        self.current_state_var = tk.StringVar()
        self.current_area_var = tk.StringVar()  # Borough/neighborhood
        self.current_salary_var = tk.StringVar(value="75000")
        self.compare_city_var = tk.StringVar()
        self.compare_state_var = tk.StringVar()
        self.compare_area_var = tk.StringVar()  # Borough/neighborhood
        self.compare_salary_var = tk.StringVar()
        self.filing_status_var = tk.StringVar(value="Single")

        # References to area widgets (for dynamic visibility)
        self._current_area_row = None
        self._current_area_combo = None
        self._compare_area_row = None
        self._compare_area_combo = None

        # Expense variables (monthly amounts)
        self.rent_var = tk.StringVar(value="")
        self.bedrooms_var = tk.StringVar(value="1")
        self.bathrooms_var = tk.StringVar(value="1")
        self.groceries_var = tk.StringVar(value="")
        self.transportation_var = tk.StringVar(value="")
        self.healthcare_var = tk.StringVar(value="")
        self.utilities_var = tk.StringVar(value="")

        # Results data
        self._current_data = None
        self._compare_data = None

        # Create layout
        self._create_layout()

        # Load profile data
        self._load_profile_data()

    def _create_layout(self):
        """Create the main layout"""
        # Main container with two columns
        main_container = ttk.Frame(self.frame)
        main_container.pack(fill="both", expand=True, padx=10, pady=10)

        # Left column - Input
        left_frame = ttk.Frame(main_container)
        left_frame.pack(side="left", fill="y", padx=(0, 10))

        # Right column - Results
        right_frame = ttk.Frame(main_container)
        right_frame.pack(side="left", fill="both", expand=True)

        self._create_input_section(left_frame)
        self._create_results_section(right_frame)

    def _create_input_section(self, parent):
        """Create the input section"""
        # Current Location Section
        current_frame = ttk.LabelFrame(parent, text="Your Current Location", padding=15)
        current_frame.pack(fill="x", pady=(0, 10))

        # Current City (free text with autocomplete suggestions)
        row = ttk.Frame(current_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="City:", width=12).pack(side="left")
        self._current_city_combo = ttk.Combobox(row, textvariable=self.current_city_var, values=KNOWN_CITIES, width=18)
        self._current_city_combo.pack(side="left", padx=5)
        self._current_city_combo.bind('<KeyRelease>', lambda e: self._on_city_typing(e, self._current_city_combo, 'current'))
        self._current_city_combo.bind('<<ComboboxSelected>>', lambda e: self._on_city_selected('current'))
        self._current_city_combo.bind('<FocusOut>', lambda e: self._on_city_focus_out('current'))
        # Hint that any city works
        ttk.Label(row, text="(any city)", foreground="gray", font=("TkDefaultFont", 7)).pack(side="left", padx=2)

        # Current State
        row = ttk.Frame(current_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="State:", width=12).pack(side="left")
        current_state_combo = ttk.Combobox(
            row, textvariable=self.current_state_var,
            values=US_STATES, state="readonly", width=18
        )
        current_state_combo.pack(side="left", padx=5)

        # Current Area (hidden by default, shown for major cities)
        self._current_area_row = ttk.Frame(current_frame)
        ttk.Label(self._current_area_row, text="Area:", width=12).pack(side="left")
        self._current_area_combo = ttk.Combobox(
            self._current_area_row, textvariable=self.current_area_var,
            values=[], state="readonly", width=18
        )
        self._current_area_combo.pack(side="left", padx=5)
        ttk.Label(self._current_area_row, text="(optional)", foreground="gray", font=("TkDefaultFont", 8)).pack(side="left")
        # Area row is NOT packed initially - shown dynamically when major city selected

        # Current Salary
        row = ttk.Frame(current_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Annual Salary:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.current_salary_var, width=15).pack(side="left", padx=5)
        ttk.Label(row, text="$", foreground="gray").pack(side="left")

        # Monthly Expenses Section
        expenses_frame = ttk.LabelFrame(parent, text="Your Monthly Expenses", padding=15)
        expenses_frame.pack(fill="x", pady=(0, 10))

        # Rent row with bed/bath
        row = ttk.Frame(expenses_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Rent:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.rent_var, width=10).pack(side="left", padx=5)
        ttk.Label(row, text="$/mo", foreground="gray").pack(side="left")

        # Bed/Bath in same row
        ttk.Label(row, text="  Bed:", width=5).pack(side="left", padx=(15, 0))
        bed_combo = ttk.Combobox(row, textvariable=self.bedrooms_var, values=["0", "1", "2", "3", "4+"], state="readonly", width=4)
        bed_combo.pack(side="left", padx=2)
        ttk.Label(row, text="Bath:").pack(side="left", padx=(5, 0))
        bath_combo = ttk.Combobox(row, textvariable=self.bathrooms_var, values=["1", "1.5", "2", "2.5", "3+"], state="readonly", width=4)
        bath_combo.pack(side="left", padx=2)

        # Groceries
        row = ttk.Frame(expenses_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Groceries:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.groceries_var, width=10).pack(side="left", padx=5)
        ttk.Label(row, text="$/mo", foreground="gray").pack(side="left")

        # Transportation
        row = ttk.Frame(expenses_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Transport:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.transportation_var, width=10).pack(side="left", padx=5)
        ttk.Label(row, text="$/mo", foreground="gray").pack(side="left")

        # Healthcare
        row = ttk.Frame(expenses_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Healthcare:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.healthcare_var, width=10).pack(side="left", padx=5)
        ttk.Label(row, text="$/mo", foreground="gray").pack(side="left")

        # Utilities
        row = ttk.Frame(expenses_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Utilities:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.utilities_var, width=10).pack(side="left", padx=5)
        ttk.Label(row, text="$/mo", foreground="gray").pack(side="left")

        # Save expenses button
        save_btn = ttk.Button(expenses_frame, text="Save Expenses", command=self._save_expenses, width=15)
        save_btn.pack(pady=(10, 0))

        # Comparison Location Section
        compare_frame = ttk.LabelFrame(parent, text="Compare To", padding=15)
        compare_frame.pack(fill="x", pady=(0, 10))

        # Compare City (free text with autocomplete suggestions)
        row = ttk.Frame(compare_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="City:", width=12).pack(side="left")
        self._compare_city_combo = ttk.Combobox(row, textvariable=self.compare_city_var, values=KNOWN_CITIES, width=18)
        self._compare_city_combo.pack(side="left", padx=5)
        self._compare_city_combo.bind('<KeyRelease>', lambda e: self._on_city_typing(e, self._compare_city_combo, 'compare'))
        self._compare_city_combo.bind('<<ComboboxSelected>>', lambda e: self._on_city_selected('compare'))
        self._compare_city_combo.bind('<FocusOut>', lambda e: self._on_city_focus_out('compare'))
        # Hint that any city works
        ttk.Label(row, text="(any city)", foreground="gray", font=("TkDefaultFont", 7)).pack(side="left", padx=2)

        # Compare State
        row = ttk.Frame(compare_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="State:", width=12).pack(side="left")
        compare_state_combo = ttk.Combobox(
            row, textvariable=self.compare_state_var,
            values=US_STATES, state="readonly", width=18
        )
        compare_state_combo.pack(side="left", padx=5)

        # Compare Area (hidden by default, shown for major cities)
        self._compare_area_row = ttk.Frame(compare_frame)
        ttk.Label(self._compare_area_row, text="Area:", width=12).pack(side="left")
        self._compare_area_combo = ttk.Combobox(
            self._compare_area_row, textvariable=self.compare_area_var,
            values=[], state="readonly", width=18
        )
        self._compare_area_combo.pack(side="left", padx=5)
        ttk.Label(self._compare_area_row, text="(optional)", foreground="gray", font=("TkDefaultFont", 8)).pack(side="left")
        # Area row is NOT packed initially - shown dynamically when major city selected

        # Compare Salary (optional)
        row = ttk.Frame(compare_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="New Salary:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.compare_salary_var, width=15).pack(side="left", padx=5)
        ttk.Label(row, text="(optional)", foreground="gray", font=("TkDefaultFont", 8)).pack(side="left")

        # Filing Status
        status_frame = ttk.LabelFrame(parent, text="Tax Filing Status", padding=10)
        status_frame.pack(fill="x", pady=(0, 10))

        filing_statuses = ["Single", "Married Filing Jointly", "Head of Household"]
        for status in filing_statuses:
            ttk.Radiobutton(
                status_frame, text=status, variable=self.filing_status_var, value=status
            ).pack(anchor="w", pady=2)

        # Compare Button
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(fill="x", pady=10)

        self._compare_btn = tb.Button(
            btn_frame, text="Compare Cities", command=self._on_compare,
            bootstyle="success", width=20
        )
        self._compare_btn.pack(pady=5)

        # Status label
        self._status_label = ttk.Label(parent, text="", foreground="gray")
        self._status_label.pack(pady=5)

    def _create_results_section(self, parent):
        """Create the results section"""
        # Summary card
        self._summary_frame = ttk.LabelFrame(parent, text="Summary", padding=15)
        self._summary_frame.pack(fill="x", pady=(0, 10))

        self._summary_label = ttk.Label(
            self._summary_frame,
            text="Enter cities above and click 'Compare Cities' to see results.",
            font=get_scaled_font("Segoe UI", FontSizes.NORMAL),
            wraplength=500
        )
        self._summary_label.pack(fill="x")

        self._equivalent_salary_label = ttk.Label(
            self._summary_frame, text="",
            font=get_scaled_font("Segoe UI", FontSizes.LARGE),
            foreground="#3fb950"
        )
        self._equivalent_salary_label.pack(fill="x", pady=(10, 0))

        # Category breakdown table
        table_frame = ttk.LabelFrame(parent, text="Cost Comparison by Category", padding=10)
        table_frame.pack(fill="both", expand=True, pady=(0, 10))

        columns = ('category', 'current_city', 'compare_city', 'difference')
        self._results_tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=10)

        self._results_tree.heading('category', text='Category')
        self._results_tree.heading('current_city', text='Current City')
        self._results_tree.heading('compare_city', text='New City')
        self._results_tree.heading('difference', text='Difference')

        self._results_tree.column('category', width=150, anchor='w')
        self._results_tree.column('current_city', width=120, anchor='center')
        self._results_tree.column('compare_city', width=120, anchor='center')
        self._results_tree.column('difference', width=120, anchor='center')

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self._results_tree.yview)
        self._results_tree.configure(yscrollcommand=scrollbar.set)

        self._results_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Chart
        chart_frame = ttk.LabelFrame(parent, text="Visual Comparison", padding=10)
        chart_frame.pack(fill="both", expand=True)

        self._fig, self._ax = plt.subplots(figsize=(8, 4))
        self._fig.patch.set_facecolor('#1e1e1e')
        self._ax.set_facecolor('#161b22')
        self._canvas = FigureCanvasTkAgg(self._fig, chart_frame)
        self._canvas.get_tk_widget().pack(fill="both", expand=True)

        self._draw_empty_chart()

    def _draw_empty_chart(self):
        """Draw placeholder chart"""
        self._ax.clear()
        self._ax.set_facecolor('#161b22')
        self._ax.text(
            0.5, 0.5, "Compare cities to see visual breakdown",
            ha='center', va='center', fontsize=12, color='#8b949e',
            transform=self._ax.transAxes
        )
        self._ax.set_xticks([])
        self._ax.set_yticks([])
        for spine in self._ax.spines.values():
            spine.set_visible(False)
        self._canvas.draw()

    def _load_profile_data(self):
        """Load current city/state and expenses from user profile"""
        try:
            profile = self.data_manager.get_user_profile()
            if profile:
                self.current_city_var.set(profile.get('city', ''))
                self.current_state_var.set(profile.get('state', ''))
                # Load expenses
                self.rent_var.set(profile.get('col_rent', ''))
                self.bedrooms_var.set(profile.get('col_bedrooms', '1'))
                self.bathrooms_var.set(profile.get('col_bathrooms', '1'))
                self.groceries_var.set(profile.get('col_groceries', ''))
                self.transportation_var.set(profile.get('col_transportation', ''))
                self.healthcare_var.set(profile.get('col_healthcare', ''))
                self.utilities_var.set(profile.get('col_utilities', ''))
                # Load salary if available
                if profile.get('col_salary'):
                    self.current_salary_var.set(profile.get('col_salary', '75000'))
        except Exception as e:
            self.logger.error(f"Error loading profile: {e}")

    def _save_expenses(self):
        """Save expenses to user profile"""
        try:
            profile = self.data_manager.get_user_profile() or {}

            # Save expense data
            profile['col_rent'] = self.rent_var.get()
            profile['col_bedrooms'] = self.bedrooms_var.get()
            profile['col_bathrooms'] = self.bathrooms_var.get()
            profile['col_groceries'] = self.groceries_var.get()
            profile['col_transportation'] = self.transportation_var.get()
            profile['col_healthcare'] = self.healthcare_var.get()
            profile['col_utilities'] = self.utilities_var.get()
            profile['col_salary'] = self.current_salary_var.get()

            # Save entire profile
            self.data_manager.save_user_profile(profile)

            self._status_label.config(text="Expenses saved!", foreground="#3fb950")
        except Exception as e:
            self.logger.error(f"Error saving expenses: {e}")
            self._status_label.config(text="Failed to save expenses", foreground="#f85149")

    def _on_city_typing(self, event, combo: ttk.Combobox, which: str):
        """Filter city autocomplete as user types - allows any city"""
        # Skip special keys
        if event.keysym in ('Up', 'Down', 'Left', 'Right', 'Return', 'Tab', 'Escape'):
            return

        typed = combo.get().strip()
        if not typed:
            combo['values'] = KNOWN_CITIES
            return

        # Filter cities that contain the typed text (case insensitive)
        typed_lower = typed.lower()
        filtered = [city for city in KNOWN_CITIES if typed_lower in city.lower()]

        # Always show filtered results, or indicate custom city is OK
        if filtered:
            combo['values'] = filtered
        else:
            # Show hint that any city can be entered
            combo['values'] = [f"(Enter any city - '{typed}' will use state averages)"]

    def _on_city_focus_out(self, which: str):
        """Handle when user leaves city field - validate and show data source"""
        if which == 'current':
            city = self.current_city_var.get().strip()
            state = self.current_state_var.get().strip()
        else:
            city = self.compare_city_var.get().strip()
            state = self.compare_state_var.get().strip()

        if not city:
            return

        # Check if this is a known city
        key = f"{city}, {state}" if state else city
        is_known = any(key.lower() == k.lower() for k in CITY_AVG_COSTS.keys())

        if not is_known and city:
            # Show status that this will use estimated data
            self._status_label.config(
                text=f"'{city}' will use state average costs + API rent data",
                foreground="#ffd93d"
            )

    def _on_city_selected(self, which: str):
        """Handle city selection - show/hide area dropdown for major cities"""
        if which == 'current':
            city = self.current_city_var.get().strip()
            area_row = self._current_area_row
            area_combo = self._current_area_combo
            area_var = self.current_area_var
        else:
            city = self.compare_city_var.get().strip()
            area_row = self._compare_area_row
            area_combo = self._compare_area_combo
            area_var = self.compare_area_var

        # Check if this city has area data
        if city in CITY_AREA_COSTS:
            areas = ["(City Average)"] + list(CITY_AREA_COSTS[city].keys())
            area_combo['values'] = areas
            area_var.set("(City Average)")
            # Show the area row
            area_row.pack(fill="x", pady=5, after=area_row.master.winfo_children()[1])
        else:
            # Hide the area row
            area_row.pack_forget()
            area_var.set("")

        # Auto-select state based on city
        self._auto_select_state(city, which)

    def _auto_select_state(self, city: str, which: str):
        """Auto-select state when a known city is selected"""
        # Find the state from CITY_AVG_COSTS
        for key in CITY_AVG_COSTS.keys():
            city_name, state_name = key.split(", ")
            if city_name.lower() == city.lower():
                if which == 'current':
                    self.current_state_var.set(state_name)
                else:
                    self.compare_state_var.set(state_name)
                break

    def _on_compare(self):
        """Handle compare button click"""
        current_city = self.current_city_var.get().strip()
        current_state = self.current_state_var.get().strip()
        compare_city = self.compare_city_var.get().strip()
        compare_state = self.compare_state_var.get().strip()

        if not current_city or not current_state:
            messagebox.showwarning("Missing Info", "Please enter your current city and state.")
            return

        if not compare_city or not compare_state:
            messagebox.showwarning("Missing Info", "Please enter a city and state to compare.")
            return

        try:
            current_salary = float(self.current_salary_var.get().replace(",", "").replace("$", ""))
        except ValueError:
            messagebox.showwarning("Invalid Salary", "Please enter a valid salary amount.")
            return

        # Get comparison salary (defaults to current)
        compare_salary_str = self.compare_salary_var.get().strip()
        if compare_salary_str:
            try:
                compare_salary = float(compare_salary_str.replace(",", "").replace("$", ""))
            except ValueError:
                compare_salary = current_salary
        else:
            compare_salary = current_salary

        self._status_label.config(text="Fetching data...", foreground="#58a6ff")
        self._compare_btn.config(state="disabled")

        # Run comparison in background thread
        def run_comparison():
            try:
                self._perform_comparison(
                    current_city, current_state, current_salary,
                    compare_city, compare_state, compare_salary
                )
            finally:
                self.frame.after(0, lambda: self._compare_btn.config(state="normal"))

        thread = threading.Thread(target=run_comparison, daemon=True)
        thread.start()

    def _perform_comparison(self, current_city, current_state, current_salary,
                            compare_city, compare_state, compare_salary):
        """Perform the actual comparison"""
        # Get average costs for both cities (including area if specified)
        current_area = self.current_area_var.get()
        compare_area = self.compare_area_var.get()

        current_city_costs = self._get_city_costs(current_city, current_state, current_area)
        compare_city_costs = self._get_city_costs(compare_city, compare_state, compare_area)

        if not current_city_costs:
            self.frame.after(0, lambda: self._show_error(f"No data found for {current_city}, {current_state}"))
            return

        if not compare_city_costs:
            self.frame.after(0, lambda: self._show_error(f"No data found for {compare_city}, {compare_state}"))
            return

        # Calculate taxes for both locations
        current_taxes = self._calculate_taxes(current_salary, current_state)
        compare_taxes = self._calculate_taxes(compare_salary, compare_state)

        # Calculate total monthly costs for each city (exclude metadata keys)
        expense_keys = ['rent', 'groceries', 'transportation', 'healthcare', 'utilities']
        current_total = sum(current_city_costs.get(k, 0) for k in expense_keys)
        compare_total = sum(compare_city_costs.get(k, 0) for k in expense_keys)

        # Calculate equivalent salary needed based on cost difference
        annual_cost_diff = (compare_total - current_total) * 12
        equivalent_salary = current_salary + annual_cost_diff

        # Update UI on main thread
        self.frame.after(0, lambda: self._display_results(
            current_city, current_state, current_area, current_city_costs, current_salary, current_taxes,
            compare_city, compare_state, compare_area, compare_city_costs, compare_salary, compare_taxes,
            equivalent_salary
        ))

    def _fetch_rent_from_api(self, city: str, state: str, bedrooms: str = "1") -> Optional[int]:
        """Fetch median rent from Cost of Living API (RapidAPI)

        Args:
            city: City name
            state: State name
            bedrooms: Number of bedrooms ("0" for studio, "1", "2", "3", "4+")

        Returns median apartment rent for the specified bedroom count, or None if API unavailable.
        Uses cache to avoid repeated API calls.
        """
        global _rent_api_cache

        # Normalize bedrooms for cache key
        br_key = bedrooms.replace("+", "plus")
        cache_key = f"{city}, {state}_{br_key}br"

        # Check cache first
        if cache_key in _rent_api_cache:
            cached = _rent_api_cache[cache_key]
            if cached.get("rent"):
                return cached["rent"]

        # Skip if no API key configured
        if not RAPIDAPI_KEY:
            return None

        try:
            url = "https://cost-of-living-and-prices.p.rapidapi.com/prices"
            headers = {
                "x-rapidapi-key": RAPIDAPI_KEY,
                "x-rapidapi-host": RAPIDAPI_HOST
            }
            params = {
                "city_name": city,
                "country_name": "United States"
            }

            response = requests.get(url, headers=headers, params=params, timeout=10)

            if response.status_code == 200:
                data = response.json()
                prices = data.get("prices", [])

                # Map bedroom count to search terms
                bedroom_search = {
                    "0": ["studio", "0 bedroom", "0-bedroom"],
                    "1": ["1 bedroom", "1-bedroom", "one bedroom"],
                    "2": ["2 bedroom", "2-bedroom", "two bedroom"],
                    "3": ["3 bedroom", "3-bedroom", "three bedroom"],
                    "4+": ["4 bedroom", "4-bedroom", "four bedroom"],
                }
                search_terms = bedroom_search.get(bedrooms, ["1 bedroom", "1-bedroom"])

                # Look for apartment rent matching bedroom count
                rent_value = None
                rent_outside_center = None

                for item in prices:
                    item_name = item.get("item_name", "").lower()
                    if "apartment" not in item_name:
                        continue

                    # Check if this matches our bedroom count
                    matches_bedrooms = any(term in item_name for term in search_terms)
                    if not matches_bedrooms:
                        continue

                    price = item.get("avg") or item.get("mid")
                    if not price:
                        continue

                    # Prefer city center rent, but save outside center as fallback
                    if "centre" in item_name or "center" in item_name:
                        rent_value = int(float(price))
                        break
                    elif "outside" in item_name and rent_outside_center is None:
                        rent_outside_center = int(float(price))
                    elif rent_value is None:
                        rent_value = int(float(price))

                # Use city center rent, or outside center if not available
                final_rent = rent_value or rent_outside_center

                if final_rent:
                    _rent_api_cache[cache_key] = {"rent": final_rent}
                    br_label = "studio" if bedrooms == "0" else f"{bedrooms}BR"
                    self.logger.info(f"Fetched median {br_label} rent for {city}: ${final_rent}")
                    return final_rent

        except requests.exceptions.RequestException as e:
            self.logger.warning(f"API request failed for {city}: {e}")
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            self.logger.warning(f"Failed to parse API response for {city}: {e}")

        return None

    def _get_state_average_costs(self, state: str) -> Dict:
        """Calculate average costs across all known cities in a state.

        Falls back to national averages if no cities found for the state.
        """
        state_cities = []
        for key, costs in CITY_AVG_COSTS.items():
            _, city_state = key.rsplit(", ", 1)
            if city_state.lower() == state.lower():
                state_cities.append(costs)

        if not state_cities:
            self.logger.debug(f"No cities found for state {state}, using national averages")
            return NATIONAL_AVG_COSTS.copy()

        # Calculate average for each expense category
        expense_keys = ['rent', 'groceries', 'transportation', 'healthcare', 'utilities']
        avg_costs = {}
        for key in expense_keys:
            values = [c.get(key, 0) for c in state_cities if c.get(key, 0) > 0]
            if values:
                avg_costs[key] = int(sum(values) / len(values))
            else:
                avg_costs[key] = NATIONAL_AVG_COSTS.get(key, 0)

        self.logger.debug(f"Calculated state averages for {state} from {len(state_cities)} cities")
        return avg_costs

    def _get_city_costs(self, city: str, state: str, area: str = "") -> Optional[Dict]:
        """Get monthly costs for a city, using API for median rent when available.

        Returns dict with costs and '_data_source' key indicating where data came from:
        - 'area': specific neighborhood/area data
        - 'city': city-level data from database
        - 'estimated': national averages (unknown city)
        - 'api_rent': rent was fetched from API
        """
        data_source = 'city'
        api_rent_used = False

        # Check for area-specific costs first
        if area and area != "(City Average)" and city in CITY_AREA_COSTS:
            if area in CITY_AREA_COSTS[city]:
                result = CITY_AREA_COSTS[city][area].copy()
                result['_data_source'] = 'area'
                return result

        # Get base costs from hardcoded data
        base_costs = None
        key = f"{city}, {state}"

        # First try exact match
        if key in CITY_AVG_COSTS:
            base_costs = CITY_AVG_COSTS[key].copy()
        else:
            # Try case-insensitive match
            key_lower = key.lower()
            for stored_key, data in CITY_AVG_COSTS.items():
                if stored_key.lower() == key_lower:
                    base_costs = data.copy()
                    break

            # Try partial match (city name only)
            if not base_costs:
                city_lower = city.lower()
                for stored_key, data in CITY_AVG_COSTS.items():
                    stored_city = stored_key.split(",")[0].strip().lower()
                    if stored_city == city_lower:
                        base_costs = data.copy()
                        break

        # Use state average as fallback for unknown cities
        if not base_costs:
            base_costs = self._get_state_average_costs(state)
            data_source = 'estimated'
            self.logger.info(f"Using state averages for unknown city: {city}, {state}")

        # Try to fetch median rent from API based on selected bedroom count
        bedrooms = self.bedrooms_var.get() if hasattr(self, 'bedrooms_var') else "1"
        api_rent = self._fetch_rent_from_api(city, state, bedrooms)
        if api_rent:
            base_costs["rent"] = api_rent
            api_rent_used = True

        # Add data source info
        if api_rent_used and data_source == 'estimated':
            base_costs['_data_source'] = 'estimated_with_api_rent'
        elif api_rent_used:
            base_costs['_data_source'] = 'city_with_api_rent'
        else:
            base_costs['_data_source'] = data_source

        return base_costs

    def _calculate_taxes(self, salary: float, state: str) -> Dict:
        """Calculate approximate taxes for a salary in a state"""
        # Federal tax (simplified progressive)
        federal_brackets = [
            (11000, 0.10), (44725, 0.12), (95375, 0.22), (182100, 0.24),
            (231250, 0.32), (578125, 0.35), (float('inf'), 0.37)
        ]

        federal_tax = 0
        prev_bracket = 0
        for bracket_limit, rate in federal_brackets:
            if salary <= bracket_limit:
                federal_tax += (salary - prev_bracket) * rate
                break
            else:
                federal_tax += (bracket_limit - prev_bracket) * rate
                prev_bracket = bracket_limit

        # State tax
        state_tax = 0
        if state in STATE_TAX_RATES and state:
            flat_rate, brackets = STATE_TAX_RATES[state]
            if flat_rate is not None:
                state_tax = salary * flat_rate
            elif brackets:
                prev_bracket = 0
                for bracket_limit, rate in brackets:
                    if salary <= bracket_limit:
                        state_tax += (salary - prev_bracket) * rate
                        break
                    else:
                        state_tax += (bracket_limit - prev_bracket) * rate
                        prev_bracket = bracket_limit

        # FICA
        social_security = min(salary, 168600) * 0.062
        medicare = salary * 0.0145

        total_tax = federal_tax + state_tax + social_security + medicare

        return {
            'federal': federal_tax,
            'state': state_tax,
            'social_security': social_security,
            'medicare': medicare,
            'total': total_tax,
            'effective_rate': (total_tax / salary * 100) if salary > 0 else 0,
            'take_home': salary - total_tax
        }

    def _show_error(self, message: str):
        """Show error message"""
        self._status_label.config(text=message, foreground="#f85149")
        messagebox.showwarning("Data Not Found", message)

    def _display_results(self, current_city, current_state, current_area, current_city_costs, current_salary, current_taxes,
                         compare_city, compare_state, compare_area, compare_city_costs, compare_salary, compare_taxes,
                         equivalent_salary):
        """Display comparison results"""
        # Check data sources for both cities
        current_source = current_city_costs.get('_data_source', 'city')
        compare_source = compare_city_costs.get('_data_source', 'city')

        # Build status message based on data sources
        status_parts = []
        if 'estimated' in current_source:
            status_parts.append(f"{current_city}: state avg")
        if 'estimated' in compare_source:
            status_parts.append(f"{compare_city}: state avg")

        if status_parts:
            status_msg = "Comparison complete! (" + ", ".join(status_parts) + ")"
            self._status_label.config(text=status_msg, foreground="#ffd93d")
        else:
            self._status_label.config(text="Comparison complete!", foreground="#3fb950")

        # Build display names (city or area if specified)
        current_display = current_area if current_area and current_area != "(City Average)" else current_city
        compare_display = compare_area if compare_area and compare_area != "(City Average)" else compare_city

        # Get user's entered expenses for current city
        user_expenses = self._get_user_expenses()

        # Calculate current total using user expenses where available, otherwise city averages
        expense_keys = ['rent', 'groceries', 'transportation', 'healthcare', 'utilities']
        current_total = 0
        for key in expense_keys:
            user_val = user_expenses.get(key, 0)
            current_total += user_val if user_val > 0 else current_city_costs.get(key, 0)

        compare_total = sum(compare_city_costs.get(k, 0) for k in expense_keys)
        cost_diff = compare_total - current_total
        cost_pct = ((compare_total / current_total) - 1) * 100 if current_total > 0 else 0

        if cost_diff > 0:
            summary = f"{compare_display} is ${cost_diff:,.0f}/mo ({abs(cost_pct):.1f}%) MORE expensive than your current costs"
            color = "#f85149"
        elif cost_diff < 0:
            summary = f"{compare_display} is ${abs(cost_diff):,.0f}/mo ({abs(cost_pct):.1f}%) LESS expensive than your current costs"
            color = "#3fb950"
        else:
            summary = f"{compare_display} has similar costs to your current spending"
            color = "#8b949e"

        self._summary_label.config(text=summary, foreground=color)

        # Equivalent salary
        self._equivalent_salary_label.config(
            text=f"To maintain your lifestyle, you'd need ${equivalent_salary:,.0f}/year in {compare_display}"
        )

        # Update table
        self._results_tree.delete(*self._results_tree.get_children())

        # Update column headers with city/area names
        self._results_tree.heading('current_city', text=f'{current_display[:12]}')
        self._results_tree.heading('compare_city', text=f'{compare_display[:12]}')

        # Get user's entered expenses for current city
        user_expenses = self._get_user_expenses()

        # Get bedroom count for rent label
        bedrooms = self.bedrooms_var.get() if hasattr(self, 'bedrooms_var') else "1"
        rent_label = "Rent (Studio)" if bedrooms == "0" else f"Rent ({bedrooms}BR)"

        # Expense categories - show user expenses for current city, actual costs for compare city
        expense_categories = [
            (rent_label, "rent"),
            ("Groceries", "groceries"),
            ("Transportation", "transportation"),
            ("Healthcare", "healthcare"),
            ("Utilities", "utilities"),
        ]

        total_current_expenses = 0
        total_compare_expenses = 0

        for label, expense_key in expense_categories:
            # Current city: use user's entered expense, or city average if not entered
            user_val = user_expenses.get(expense_key, 0)
            if user_val > 0:
                current_val = user_val
                display_label = label
            else:
                current_val = current_city_costs.get(expense_key, 0)
                display_label = f"{label} (avg)"

            # Compare city: always use actual city costs
            compare_val = compare_city_costs.get(expense_key, 0)

            total_current_expenses += current_val
            total_compare_expenses += compare_val
            diff = compare_val - current_val
            diff_str = f"${diff:+,.0f}/mo"

            self._results_tree.insert('', 'end', values=(
                display_label,
                f"${current_val:,.0f}/mo",
                f"${compare_val:,.0f}/mo",
                diff_str
            ))

        # Total monthly expenses
        if total_current_expenses > 0:
            exp_diff = total_compare_expenses - total_current_expenses
            self._results_tree.insert('', 'end', values=(
                "Total Monthly Expenses",
                f"${total_current_expenses:,.0f}/mo",
                f"${total_compare_expenses:,.0f}/mo",
                f"${exp_diff:+,.0f}/mo"
            ))

        # Separator
        self._results_tree.insert('', 'end', values=("", "", "", ""))

        # Tax comparison rows
        self._results_tree.insert('', 'end', values=(
            "Annual Salary",
            f"${current_salary:,.0f}",
            f"${compare_salary:,.0f}",
            f"${compare_salary - current_salary:+,.0f}"
        ))
        self._results_tree.insert('', 'end', values=(
            "State Income Tax",
            f"${current_taxes['state']:,.0f}/yr",
            f"${compare_taxes['state']:,.0f}/yr",
            f"${compare_taxes['state'] - current_taxes['state']:+,.0f}"
        ))
        self._results_tree.insert('', 'end', values=(
            "Total Taxes",
            f"${current_taxes['total']:,.0f}/yr",
            f"${compare_taxes['total']:,.0f}/yr",
            f"${compare_taxes['total'] - current_taxes['total']:+,.0f}"
        ))
        self._results_tree.insert('', 'end', values=(
            "Take-Home Pay",
            f"${current_taxes['take_home']:,.0f}/yr",
            f"${compare_taxes['take_home']:,.0f}/yr",
            f"${compare_taxes['take_home'] - current_taxes['take_home']:+,.0f}"
        ))

        # Calculate remaining money after taxes and necessities
        if total_current_expenses > 0:
            self._results_tree.insert('', 'end', values=("", "", "", ""))

            # Annual expenses
            annual_current_expenses = total_current_expenses * 12
            annual_compare_expenses = total_compare_expenses * 12

            # Remaining money = take-home - annual expenses
            current_remaining = current_taxes['take_home'] - annual_current_expenses
            compare_remaining = compare_taxes['take_home'] - annual_compare_expenses
            remaining_diff = compare_remaining - current_remaining

            # Color code remaining money
            self._results_tree.insert('', 'end', values=(
                "Annual Expenses",
                f"${annual_current_expenses:,.0f}/yr",
                f"${annual_compare_expenses:,.0f}/yr",
                f"${annual_compare_expenses - annual_current_expenses:+,.0f}"
            ))

            self._results_tree.insert('', 'end', values=(
                "💰 REMAINING MONEY",
                f"${current_remaining:,.0f}/yr",
                f"${compare_remaining:,.0f}/yr",
                f"${remaining_diff:+,.0f}"
            ))

            # Monthly remaining
            monthly_current_remaining = current_remaining / 12
            monthly_compare_remaining = compare_remaining / 12
            self._results_tree.insert('', 'end', values=(
                "Monthly Disposable",
                f"${monthly_current_remaining:,.0f}/mo",
                f"${monthly_compare_remaining:,.0f}/mo",
                f"${(monthly_compare_remaining - monthly_current_remaining):+,.0f}"
            ))

        # Update chart - user expenses for current city, actual costs for compare city
        self._draw_comparison_chart(current_display, current_city_costs, compare_display, compare_city_costs, user_expenses)

    def _get_user_expenses(self) -> Dict:
        """Get user's current monthly expenses from input fields"""
        expenses = {}
        try:
            rent_str = self.rent_var.get().replace(",", "").replace("$", "").strip()
            expenses['rent'] = float(rent_str) if rent_str else 0
        except ValueError:
            expenses['rent'] = 0

        try:
            groceries_str = self.groceries_var.get().replace(",", "").replace("$", "").strip()
            expenses['groceries'] = float(groceries_str) if groceries_str else 0
        except ValueError:
            expenses['groceries'] = 0

        try:
            transport_str = self.transportation_var.get().replace(",", "").replace("$", "").strip()
            expenses['transportation'] = float(transport_str) if transport_str else 0
        except ValueError:
            expenses['transportation'] = 0

        try:
            health_str = self.healthcare_var.get().replace(",", "").replace("$", "").strip()
            expenses['healthcare'] = float(health_str) if health_str else 0
        except ValueError:
            expenses['healthcare'] = 0

        try:
            util_str = self.utilities_var.get().replace(",", "").replace("$", "").strip()
            expenses['utilities'] = float(util_str) if util_str else 0
        except ValueError:
            expenses['utilities'] = 0

        expenses['bedrooms'] = self.bedrooms_var.get()
        expenses['bathrooms'] = self.bathrooms_var.get()

        return expenses

    def _scale_expenses(self, user_expenses: Dict, current_city_costs: Dict, compare_city_costs: Dict) -> Dict:
        """Scale user expenses to the comparison city based on city average cost ratios"""
        scaled = {}

        expense_keys = ['rent', 'groceries', 'transportation', 'healthcare', 'utilities']

        for expense_key in expense_keys:
            user_val = user_expenses.get(expense_key, 0)
            if user_val > 0:
                current_avg = current_city_costs.get(expense_key, 1)
                compare_avg = compare_city_costs.get(expense_key, 1)
                # Scale user expense by ratio of city averages
                if current_avg > 0:
                    scaled[expense_key] = user_val * (compare_avg / current_avg)
                else:
                    scaled[expense_key] = compare_avg
            else:
                scaled[expense_key] = 0

        return scaled

    def _draw_comparison_chart(self, current_city, current_city_costs, compare_city, compare_city_costs, user_expenses=None):
        """Draw comparison bar chart - user expenses for current, actual costs for compare"""
        self._ax.clear()
        self._ax.set_facecolor('#161b22')

        # Get bedroom label for rent category
        bedrooms = self.bedrooms_var.get() if hasattr(self, 'bedrooms_var') else "1"
        rent_label = "Studio" if bedrooms == "0" else f"{bedrooms}BR Rent"

        categories = [rent_label, 'Groceries', 'Transport', 'Healthcare', 'Utilities']
        expense_keys = ['rent', 'groceries', 'transportation', 'healthcare', 'utilities']

        # Current city: use user expenses where available, otherwise city averages
        current_values = []
        for k in expense_keys:
            user_val = user_expenses.get(k, 0) if user_expenses else 0
            current_values.append(user_val if user_val > 0 else current_city_costs.get(k, 0))

        # Compare city: always use actual city costs
        compare_values = [compare_city_costs.get(k, 0) for k in expense_keys]

        x = range(len(categories))
        width = 0.35

        # Label shows "Your Costs" if using user expenses, otherwise city name
        has_user_expenses = user_expenses and any(user_expenses.get(k, 0) > 0 for k in expense_keys)
        current_label = "Your Costs" if has_user_expenses else current_city[:15]

        bars1 = self._ax.bar([i - width/2 for i in x], current_values, width,
                             label=current_label, color='#58a6ff', alpha=0.8)
        bars2 = self._ax.bar([i + width/2 for i in x], compare_values, width,
                             label=compare_city[:15], color='#f78166', alpha=0.8)

        # Add value labels on bars
        for bar in bars1:
            if bar.get_height() > 0:
                self._ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                              f'${bar.get_height():,.0f}', ha='center', va='bottom',
                              fontsize=7, color='#58a6ff')
        for bar in bars2:
            if bar.get_height() > 0:
                self._ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                              f'${bar.get_height():,.0f}', ha='center', va='bottom',
                              fontsize=7, color='#f78166')

        self._ax.set_ylabel('Monthly Cost ($)', color='#f0f6fc')
        self._ax.set_xticks(x)
        self._ax.set_xticklabels(categories, color='#f0f6fc', fontsize=9)
        self._ax.tick_params(axis='y', colors='#f0f6fc')

        for spine in self._ax.spines.values():
            spine.set_color('#30363d')

        legend = self._ax.legend(loc='upper right', fontsize=8, framealpha=0.9,
                                  facecolor='#161b22', edgecolor='#30363d')
        for text in legend.get_texts():
            text.set_color('#f0f6fc')

        self._fig.tight_layout()
        self._canvas.draw()

    def update_display(self):
        """Refresh display (called by dashboard)"""
        self._load_profile_data()
