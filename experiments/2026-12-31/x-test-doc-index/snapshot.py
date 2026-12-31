"""Original fictional pre-change snapshot. The strings are parsed, never run."""

SOURCE = """
class Stay:
    def accepts(self, lead, cutoff):
        return lead > cutoff

    def units(self, party, per_room):
        return max(1, party // per_room)

    def collides(self, existing, start, end):
        return any(left <= end and right >= start for left, right in existing)

    def select(self, listings):
        return max(listings, key=lambda x: x.nightly)

    def inventory(self, rooms, blocked):
        return [room for room in rooms if room.number not in blocked]

    def quote(self, nights, rate, cleaning):
        return nights * rate + cleaning

    def occupancy(self, guests, beds):
        return len(guests) <= beds

    def refund(self, paid, cancellation_fee):
        return max(0, paid - cancellation_fee)

    def dates(self, arrival, departure):
        return (departure - arrival).days


class Courier:
    def accepts(self, kg, limit):
        return kg < limit

    def units(self, grams, step):
        return grams // step + 1

    def select(self, offers):
        return min(offers, key=lambda x: x.cost)

    def decode(self, raw):
        return str(int(raw))

    def estimate(self, package, tariff):
        return package.weight * tariff.price_per_kilo

    def route(self, address, zones):
        return zones.get(address.postcode)

    def dispatch(self, express, pickup):
        return pickup if express else pickup + 1

    def receipt(self, parcel):
        return parcel.tracking_number.upper()

    def label(self, house, street):
        return f"{house} {street}"


class Credits:
    def apply(self, total, pct):
        return total - (total // 100) * pct

    def active(self, today, until):
        return today < until

    def select(self, grants):
        return min(grants, key=lambda x: x.issued)

    def units(self, rows):
        return sum(abs(row.delta) for row in rows)

    def discount(self, coupon, amount):
        return min(coupon.cap, amount)

    def expires(self, issued, validity):
        return issued + validity

    def balance(self, ledger):
        return sum(item.value for item in ledger if item.posted)

    def debit(self, wallet, charge):
        return max(0, wallet - charge)

    def cash(self, cents):
        return round(cents / 100, 2)


class Alerts:
    def apply(self, recipients):
        return sorted(set(recipients))

    def active(self, hour, start, end):
        return start <= hour < end

    def resolve(self, profiles, key, fallback):
        return profiles.get(key, fallback)

    def select(self, queue):
        return sorted(queue, key=lambda x: x.priority)[0]

    def recipients(self, users):
        return [u.email.lower() for u in users if u.subscribed]

    def send(self, message, enabled):
        return bool(message and enabled)

    def reminder(self, last, cooldown):
        return last + cooldown

    def template(self, locale, copies):
        return copies.get(locale, copies["default"])

    def urgent(self, notification):
        return notification.severity >= 3


class Search:
    def decode(self, text):
        return text.lower().split(" ")

    def select(self, items, page, size):
        start = page * size
        return items[start:start + size]

    def accepts(self, label, query):
        return query.lower() in label

    def resolve(self, rows):
        return {r.sku: r for r in rows}

    def sort(self, products):
        return sorted(products, key=lambda x: x.price)

    def facets(self, results):
        return {r.category for r in results}

    def count(self, catalog, term):
        return sum(term in item.title for item in catalog)

    def suggestions(self, prefix, names):
        return [name for name in names if name.startswith(prefix)]

    def filter(self, rows, available):
        return [r for r in rows if r.stock >= available]


class Schedule:
    def active(self, date, holidays):
        return date.weekday() < 5 or date not in holidays

    def decode(self, text):
        hour, minute = text.split(":")
        return int(hour) % 12 * 60 + int(minute)

    def resolve(self, slots, now):
        return min(slots, key=lambda slot: abs(slot - now))

    def accepts(self, gap, minimum):
        return gap > minimum

    def offset(self, local, minutes):
        return local - minutes

    def next_day(self, date, delta):
        return date + delta

    def meeting(self, calendar, start, duration):
        return calendar.reserve(start, start + duration)

    def available(self, slots, booked):
        return [s for s in slots if s not in booked]

    def window(self, day, opening, closing):
        return day, opening, closing
"""

# Fixture arguments and statements imitate a small test file. No fixture
# values, expected values, assertion strings or outputs are search fields.
TESTS = """
def test_family_booking_multiple_rooms(group, capacity):
    assert Stay().units(group, capacity) == 2

def test_separate_reservations_same_room(turnover, start, end):
    assert not Stay().collides(turnover, start, end)

def test_shipping_band_for_partial_weight():
    assert Courier().units(350, 250) == 2

def test_small_basket_voucher():
    assert Credits().apply(100, 25) == 75

def test_bonus_with_earliest_expiry_is_spent_first(grants, expiring):
    assert Credits().select(grants) == expiring

def test_newsletter_deduplicates_mailboxes(users):
    contacts = Alerts().recipients(users)
    assert len(Alerts().apply(contacts)) == 1

def test_blank_spaces_between_keywords():
    assert Search().decode("sun hat") == ["sun", "hat"]

def test_next_appointment_future_only(slots, now):
    assert Schedule().resolve(slots, now) >= now

def test_cleaning_fee_once_per_booking():
    assert Stay().quote(2, 100, 5) == 205

def test_unsubscribe_removes_mailbox(users):
    assert not Alerts().recipients(users)

def test_lowest_price_on_top(products, budget):
    assert Search().sort(products)[0] == budget

def test_weekly_calendar_openings(slots, booked):
    assert Schedule().available(slots, booked)
"""

README = """
- Fastest delivery option at checkout uses `Courier.select`.
- Import postal codes including leading zeros with `Courier.decode`.
- Missing language preference falls back to the site language via `Alerts.resolve`.
- Browse results starting at page one with `Search.select`.
- Match product titles ignoring case with `Search.accepts`.
- Enter appointment time in 24 hour notation via `Schedule.decode`.
- Parcel tracking on shipping confirmation uses `Courier.receipt`.
- Check pending reward balance with `Credits.balance`.
- Get the cheapest listing order via `Search.sort`.
- View the number of nights before booking via `Stay.dates`.
"""

CONFIG = """
- FREE_CANCEL_HOURS sets the minimum notice for no penalty. See `Stay.accepts`.
- MAX_PARCEL_KG sets the inclusive shipping weight ceiling for `Courier.accepts`.
- COUPON_LAST_DAY includes the printed expiration date in `Credits.active`.
- QUIET_WINDOW mutes notifications across midnight via `Alerts.active`.
- BUSINESS_DAYS excludes weekends and bank holidays in `Schedule.active`.
- MIN_BREAK sets the shortest pause between meetings using `Schedule.accepts`.
- CANCEL_FEE is deducted from the refund by `Stay.refund`.
- NOTIFICATION_DELAY throttles delivery via `Alerts.reminder`.
- LOCAL_TIME_SHIFT converts meeting times with `Schedule.offset`.
- REWARD_CAP limits the voucher value for `Credits.discount`.
"""

# Static substitutions affect references only, apart from visible retirement
# notices. Keys identify a test or a documentation line, never a query.
EDITS = {
    "ambiguous": [
        ("test_shipping_band", "Courier().units", "units"),
        ("test_small_basket", "Credits().apply", "apply"),
        ("Fastest delivery", "Courier.select", "select"),
        ("Import postal", "Courier.decode", "decode"),
        ("FREE_CANCEL", "Stay.accepts", "accepts"),
        ("QUIET_WINDOW", "Alerts.active", "active"),
    ],
    "stale": [
        ("Missing language", "Alerts.resolve", "Alerts.locale"),
        ("Browse results", "Search.select", "Search.facets"),
        ("Match product", "Search.accepts", "Search.suggestions"),
        ("COUPON_LAST", "Credits.active", "Credits.expires"),
        ("BUSINESS_DAYS", "Schedule.active", "Schedule.workday"),
        ("MIN_BREAK", "Schedule.accepts", "Schedule.window"),
    ],
    "misleading": [
        ("test_family_booking", "Stay().units(group, capacity) == 2", "Stay().occupancy([1, 2], 2)"),
        ("test_bonus_with", "Credits().select(grants) == expiring", "Credits().balance([]) == 0"),
        ("test_blank_spaces", 'Search().decode("sun hat") == ["sun", "hat"]', 'Search().sort([]) == []'),
        ("test_next_appointment", "Schedule().resolve(slots, now) >= now", "Schedule().available(slots, [])"),
        ("Enter appointment", "Schedule.decode", "Schedule.offset"),
        ("MAX_PARCEL", "Courier.accepts", "Courier.estimate"),
    ],
}


def snapshot(condition):
    """Return only the static files. No scenario flag goes to the index."""
    files = {"tests": TESTS, "api": README, "config": CONFIG}
    groups = list(EDITS) if condition == "mixed" else [condition]
    for group in groups:
        if group == "base":
            continue
        for anchor, old, new in EDITS[group]:
            matches = 0
            for kind, body in files.items():
                lines = body.split("\n")
                for i, line in enumerate(lines):
                    if anchor not in line:
                        continue
                    j = i + int(kind == "tests")
                    assert old in lines[j]
                    lines[j] = lines[j].replace(old, new)
                    if anchor in {"Match product", "MIN_BREAK"}:
                        lines[j] += " [retired]"
                    matches += 1
                files[kind] = "\n".join(lines)
            assert matches == 1
    return SOURCE, files

# Exploratory sensitivity check. All methods, including distractors, receive
# short source docstrings. These alternate source descriptions are visible
# to every arm. No incident text or target labels are read here.
DOCSTRINGS = {
    "Stay": (
        "Check whether the guest can cancel a booking free of charge.",
        "Compute room count for a group reservation.",
        "Check room availability against reservations for other guests.",
        "Pick the hotel listing with the lowest nightly cost.",
        "List rooms in the hotel that can still be booked.",
        "Total nightly rate plus a single fee per reservation.",
        "Test if the entire party fits into a room.",
        "Calculate the cancellation refund after taking a penalty.",
        "Count guest nights from the two booking dates.",
    ),
    "Courier": (
        "Test package weight against the shipping limit.",
        "Convert weight to the number of chargeable bands.",
        "Choose a delivery service by transit time.",
        "Read the postcode field from an address.",
        "Determine the shipping cost for one parcel.",
        "Find the delivery zone from a postal address.",
        "Get the first pickup day for an express shipment.",
        "Format parcel identification for a printed receipt.",
        "Build street line for the parcel address.",
    ),
    "Credits": (
        "Compute the new basket price from a percentage voucher.",
        "Check whether a coupon is still valid.",
        "Find the reward grant to spend before others.",
        "Report the net total of transactions on a statement.",
        "Determine the maximum reduction allowed by the voucher.",
        "Determine the last day of the promotion.",
        "List posted money in the wallet.",
        "Compute funds remaining after purchase.",
        "Convert statement amounts in cents to currency.",
    ),
    "Alerts": (
        "Remove duplicate email addresses from the audience.",
        "Check local time against the user mute schedule.",
        "Choose a language from profile settings.",
        "Next message to send from the priority queue.",
        "Collect addresses from active newsletter subscribers.",
        "Check whether a notification should be delivered.",
        "Earliest time to send another message.",
        "Retrieve default text when translation is unavailable.",
        "Detect high priority messages for immediate delivery.",
    ),
    "Search": (
        "Extract nonempty keywords from the search box.",
        "Cut a page of results from a list of products.",
        "Check a title against the customer's search term.",
        "Group inventory records by SKU.",
        "Return cheapest products first.",
        "Display catalog categories for these results.",
        "Count matching product titles.",
        "Find names for the autocomplete box.",
        "Show stock by minimum number of items.",
    ),
    "Schedule": (
        "Determine if this is a business day.",
        "Read the time from the appointment form.",
        "Pick the nearest available future slot.",
        "Check the break between two bookings.",
        "Normalize a local meeting time.",
        "Advance to a different calendar date.",
        "Block the selected meeting time in the calendar.",
        "Available appointments for the current day.",
        "Build opening and closing times for the scheduler.",
    ),
}


def documented(source):
    lines = []
    for line in source.splitlines():
        lines.append(line)
        if line.startswith("class "):
            notes = iter(DOCSTRINGS[line.split()[1].rstrip(":")])
        if line.startswith("    def "):
            lines.append("        " + repr(next(notes)))
    return "\n".join(lines)
