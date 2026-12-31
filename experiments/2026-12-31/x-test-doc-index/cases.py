"""Evaluation-only data. Nothing here is an input to the index."""

# One synthetic requirement violation per source method. The witness states
# the basis for the label. Two phrasings share a label and are not IID.
CASES = (
    ("Stay.accepts", "lead=24, cutoff=24 disallows an inclusive cancellation",
     "Guest pays a penalty with exactly 24 hours notice",
     "Free cancellation refused right at the deadline"),
    ("Stay.units", "five guests, two beds per room yields just two rooms",
     "Family booking has too few rooms for five guests",
     "Party of seven gets only three doubles"),
    ("Stay.collides", "intervals [1,3) and [3,5) touch without overlapping",
     "Two consecutive reservations for the same room conflict",
     "Cannot check in on the previous guest departure date"),
    ("Stay.select", "nightly prices 40 and 90 give the more expensive option",
     "Most expensive listing offered instead of the cheapest",
     "Hotel recommendation ignores the lower nightly rate"),

    ("Courier.accepts", "kg=10, limit=10 fails at the inclusive boundary",
     "Shipping refused at the maximum parcel weight",
     "Ten kilo package rejected despite ten kilo limit"),
    ("Courier.units", "500 grams at a 250 gram step yields three bands",
     "Shipping costs an extra band for an exact multiple",
     "500 grams billed as three steps of 250"),
    ("Courier.select", "cheapest offer takes five days, express takes one",
     "Fastest delivery option at checkout takes five days",
     "Express parcel goes by the cheap slow service"),
    ("Courier.decode", "the string 00127 loses two digits",
     "Postal code loses leading zeros on import",
     "Printed address shows only three digits of the postcode"),

    ("Credits.apply", "a subtotal of 80 at 25 percent receives no discount",
     "Voucher does nothing on a small basket",
     "Percentage savings vanish below a hundred cents"),
    ("Credits.active", "today equals until, the last valid date is rejected",
     "Coupon invalid on its printed expiration day",
     "Promotion ends one day too early"),
    ("Credits.select", "an older grant expiring later is consumed first",
     "Bonus with earliest expiry left unspent",
     "Rewards disappear tomorrow while older points are used"),
    ("Credits.units", "a negative ledger entry increases the reported sum",
     "Wallet total grows after a purchase",
     "Negative reward entry adds money to the statement"),

    ("Alerts.apply", "two case variants of one mailbox survive the set",
     "Duplicate newsletter for mixed case mailboxes",
     "Same email address in capitals gets two messages"),
    ("Alerts.active", "hour=1, start=22, end=6 fails inside the mute period",
     "Notifications arrive after midnight during quiet hours",
     "Phone keeps buzzing at one in the morning"),
    ("Alerts.resolve", "a stored null suppresses the non-null fallback",
     "Missing language preference shows empty text",
     "No default translation for profile with blank locale"),
    ("Alerts.select", "priority 1 wins over 9 where larger means more urgent",
     "Critical notification delayed behind normal mail",
     "Queue serves lowest priority item first"),

    ("Search.decode", "a doubled space introduces an empty term",
     "Extra spaces between keywords produce a blank result",
     "Double space in the search box hides all products"),
    ("Search.select", "page=1 and size=10 starts at item eleven",
     "First page of results starts at eleven",
     "Opening the catalog skips the first ten items"),
    ("Search.accepts", "query hat does not match product label HAT",
     "Product titles in upper case never match",
     "Cannot find capitalized names with lowercase query"),
    ("Search.resolve", "two warehouses with the same SKU collapse into one row",
     "Catalog loses stock across warehouses for identical products",
     "Only the last row survives when SKU repeats"),

    ("Schedule.active", "an ordinary Sunday and a holiday Monday both qualify",
     "Bookings offered on weekends and bank holidays",
     "Calendar still open on Sunday"),
    ("Schedule.decode", "13:45 becomes 105 minutes after midnight",
     "Appointment time from 24 hour input shifts to morning",
     "Afternoon event appears twelve hours early"),
    ("Schedule.resolve", "slots 9 and 14 around now=10 give a past time",
     "Next appointment suggestion already in the past",
     "Closest slot yesterday beats tomorrow"),
    ("Schedule.accepts", "gap=minimum=15 rejects an allowed break",
     "Exactly fifteen minutes break between meetings rejected",
     "Scheduler refuses the minimum gap"),
)

# Independently designated primary behavior for each named artifact. A helper
# really called in setup can still be a false association for this purpose.
TEST_INTENT = {
    "test_family_booking_multiple_rooms": "Stay.units",
    "test_separate_reservations_same_room": "Stay.collides",
    "test_shipping_band_for_partial_weight": "Courier.units",
    "test_small_basket_voucher": "Credits.apply",
    "test_bonus_with_earliest_expiry_is_spent_first": "Credits.select",
    "test_newsletter_deduplicates_mailboxes": "Alerts.apply",
    "test_blank_spaces_between_keywords": "Search.decode",
    "test_next_appointment_future_only": "Schedule.resolve",
    "test_cleaning_fee_once_per_booking": "Stay.quote",
    "test_unsubscribe_removes_mailbox": "Alerts.recipients",
    "test_lowest_price_on_top": "Search.sort",
    "test_weekly_calendar_openings": "Schedule.available",
}
API_INTENT = (
    "Courier.select", "Courier.decode", "Alerts.resolve", "Search.select",
    "Search.accepts", "Schedule.decode", "Courier.receipt", "Credits.balance",
    "Search.sort", "Stay.dates",
)
CONFIG_INTENT = (
    "Stay.accepts", "Courier.accepts", "Credits.active", "Alerts.active",
    "Schedule.active", "Schedule.accepts", "Stay.refund", "Alerts.reminder",
    "Schedule.offset", "Credits.discount",
)
INTENT = {("tests", name): value for name, value in TEST_INTENT.items()}
for kind, labels in (("api", API_INTENT), ("config", CONFIG_INTENT)):
    INTENT.update({(kind, i): label for i, label in enumerate(labels)})
