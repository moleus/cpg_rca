"""Small executable fixtures, independent of any upstream datasets."""


class Parcels:
    def pack(self, units, labels, events):
        try:
            tier = self.read_tier(labels)
            size = self.capacity(tier)
            count = self.cartons(units, size)
            return self.add_spare(count)
        except Exception:
            events.append("shipment preparation aborted")
            raise

    def read_tier(self, labels):
        return int(labels.split("/")[0])

    def capacity(self, tier):
        return {1: 2, 2: 4}[tier]

    def cartons(self, units, size):
        return (units + size - 1) // size

    def add_spare(self, count):
        return count + 1


class Receipts:
    def preview(self, record, events):
        try:
            row = self.read_fields(record)
            ix = self.select_column()
            value = self.amount(row, ix)
            return self.currency(value)
        except Exception:
            events.append("cannot format purchase summary")
            raise

    def read_fields(self, record):
        return record.split("|")

    def select_column(self):
        return 2

    def amount(self, row, ix):
        return int(row[ix])

    def currency(self, value):
        return f"EUR {value / 100:.2f}"


class Clock:
    def duration(self, first, last, events):
        try:
            a = self.minutes(first)
            b = self.minutes(last)
            elapsed = self.span(a, b)
            self.check(elapsed)
            return self.as_seconds(elapsed)
        except Exception:
            events.append("invalid time window")
            raise

    def minutes(self, timestamp):
        h, m = timestamp.split(":")
        return int(h) * 60 + int(m)

    def span(self, a, b):
        return b - a

    def check(self, delta):
        if delta < 0:
            raise ValueError("negative interval")

    def as_seconds(self, elapsed):
        return elapsed * 60


class Catalog:
    def lookup(self, raw, events):
        try:
            text = self.decode(raw)
            key = self.alias(text)
            item = self.get_item(key)
            return self.display(item)
        except Exception:
            events.append("cannot resolve product identifier")
            raise

    def decode(self, raw):
        return raw.decode("utf8")

    def alias(self, text):
        return text.strip().lower()

    def get_item(self, key):
        return {"café": "Espresso", "tea": "Oolong"}[key]

    def display(self, item):
        return item.upper()
