"""
Constants
Contains all constant values used throughout the application.
"""
VALID_TRANSACTION_TYPES = ['Income', 'Expense', 'Contribution']

# Transaction categories
INCOME_CATEGORIES = [
    "Salary", "Freelance", "Investment", "Business", "Other Income"
]

EXPENSE_CATEGORIES = [
    "Food & Dining", "Transportation", "Shopping", "Entertainment",
    "Housing", "Utilities", "Insurance", "Healthcare", "Education", "Travel", "Pet", "Other Expenses"
]

CONTRIBUTION_CATEGORIES = [
    "401k", "IRA", "Roth IRA", "Emergency Fund", "General Savings", "Other Savings", "Loan"
]

# Subcategory mappings
INCOME_SUBCATEGORIES = {
    "Salary": ["Base Pay", "Overtime", "Bonus", "Commission", "Relocation"],
    "Freelance": ["Consulting", "Design", "Writing", "Development", "Other"],
    "Investment": ["Dividends", "Interest", "Capital Gains", "Rental Income"],
    "Business": ["Sales", "Services", "Products", "Other Revenue"],
    "Other Income": ["Gifts", "Refunds", "Cashback", "Other"]
}

EXPENSE_SUBCATEGORIES = {
    "Food & Dining": ["Groceries", "Restaurant", "Fast Food", "Coffee", "Delivery", "Cafeteria","Specialty"],
    "Transportation": ["Gas", "Public Transit", "Uber/Taxi", "Parking", "Maintenance"],
    # "Mixed/Multiple Items" is for a big-box run (Target/Walmart/etc.) that
    # bundled several unrelated kinds of items into one transaction with no
    # itemized breakdown - picking one "real" subcategory would just be a
    # guess, so this names that state explicitly instead of forcing one.
    "Shopping": ["Clothing", "Electronics", "Home", "Books", "Gift", "Self-Care", "Mixed/Multiple Items", "Unknown"],
    "Entertainment": ["Events", "Movies", "Games", "Hobbies", "Subscriptions", "Sports & Recreation"],
    # Split out of the old single "Bills & Utilities" category: Housing (what
    # you pay to live somewhere), Utilities (metered/recurring home services),
    # and Insurance (now its own top-level category below, not folded in here).
    "Housing": ["Rent", "Mortgage", "HOA Fees", "Property Tax", "Maintenance", "Improvement"],
    "Utilities": ["Electric", "Gas", "Water", "Trash & Sewer", "Internet", "Phone"],
    "Insurance": ["Health", "Home/Renters", "Auto", "Life", "Other"],
    "Loans":["Interest","Principal"],
    "Healthcare": ["Doctor", "Dentist", "Pharmacy", "Gym", "Vision"],
    "Education": ["Tuition", "Books", "Courses", "Training", "Certification"],
    # Expanded beyond Flights/Hotels/Car Rental so day-to-day trip spending
    # (food, local transit, incidental shopping) stays grouped under Travel
    # instead of bleeding into the regular monthly categories, where it would
    # look like an ordinary month suddenly overspent rather than a trip.
    "Travel": ["Flights", "Hotels", "Car Rental", "Local Transportation", "Food & Dining", "Groceries", "Shopping", "Entertainment", "Tours", "Logistics", "Other"],
    # Split "Basic Needs & Toys" into Food & Litter (recurring consumables)
    # vs Toys & Accessories (occasional, non-consumable), and added
    # Medication (prescriptions/flea-tick treatment bought on its own, not
    # tied to a Vet visit) and Boarding/Sitting (cat-sitting, pet hotel).
    "Pet": ["Vet", "Medication", "Food & Litter", "Boarding/Sitting", "Grooming", "Toys & Accessories", "Other"],
    "Other": ["Gifts", "Donations", "Fees", "Miscellaneous"]
}

CONTRIBUTION_SUBCATEGORIES = {
    "401k": ["Employee Contribution", "Employer Match", "Rollover"],
    "IRA": ["Traditional Contribution", "Rollover", "Conversion"],
    "Roth IRA": ["Contribution", "Conversion", "Rollover"],
    "Emergency Fund": ["Automatic Transfer", "Manual Deposit", "Other"],
    "General Savings": ["Regular Deposit", "Windfall", "Other"],
    "Other Savings": ["HSA", "529 Plan", "Brokerage", "Other"],
    "Loan":["Mortgage","Auto Loan","Student Loan", "Personal Loan", "Credit Card", "Other Loan", "Prior Payment"]
}

# Date range options
DATE_RANGES = [
    "All Time", "Last 30 Days", "Last 90 Days", "Last 6 Months", "Last Year"
]

# Visualization styles
SEABORN_STYLES = [
    "whitegrid", "darkgrid", "white", "dark", "ticks"
]

COLOR_PALETTES = [
    "husl", "Set2", "viridis", "muted", "bright", "pastel", "dark"
]

# Chart colors
INCOME_COLOR = '#2E8B57'  # Sea Green
EXPENSE_COLOR = '#CD5C5C'  # Indian Red
BALANCE_COLOR = '#4472C4'  # Blue

# Category colors for consistent chart coloring
CATEGORY_COLORS = {
    # Income categories (greens/teals)
    "Salary": '#2E8B57',
    "Freelance": '#3CB371',
    "Investment": '#20B2AA',
    "Business": '#48D1CC',
    "Other Income": '#66CDAA',

    # Expense categories (varied palette)
    "Food & Dining": '#FF6B6B',
    "Transportation": '#4ECDC4',
    "Shopping": '#FFE66D',
    "Entertainment": '#C44DFF',
    "Housing": '#FF8C42',
    "Utilities": '#FFA75E',
    "Insurance": '#E85D75',
    "Healthcare": '#95E1D3',
    "Education": '#6BCB77',
    "Travel": '#4D96FF',
    "Pet": "#7A7A6C",
    "Other Expenses": '#B8B8B8',

    # Savings categories (blues/purples)
    "401k": '#5B5EA6',
    "IRA": '#9B5DE5',
    "Roth IRA": '#7B68EE',
    "Emergency Fund": '#00BBF9',
    "General Savings": '#00F5D4',
    "Other Savings": '#A8DADC',
}

# File formats for export
EXPORT_FORMATS = [
    ("PNG files", "*.png"),
    ("PDF files", "*.pdf"), 
    ("SVG files", "*.svg")
]

CSV_FORMATS = [
    ("CSV files", "*.csv"),
    ("All files", "*.*")
]

HTML_FORMATS = [
    ("HTML files", "*.html"),
    ("All files", "*.*")
]

MONTH_NAMES = {
    1: 'January', 2: 'February', 3: 'March', 4: 'April',
    5: 'May', 6: 'June', 7: 'July', 8: 'August',
    9: 'September', 10: 'October', 11: 'November', 12: 'December'
}

ANNUAL_ONLY_CATEGORIES = ["Travel", "Healthcare", "Pet", "Education"]

# Subscription/recurring bill frequencies
SUBSCRIPTION_FREQUENCIES = [
    ('Weekly', 'weekly'),
    ('Biweekly', 'biweekly'),
    ('Monthly', 'monthly'),
    ('Every 2 Months', 'bimonthly'),
    ('Quarterly', 'quarterly'),
    ('Every 6 Months', 'semiannual'),
    ('Annual', 'annual')
]