"""Order pipeline: the larger subject of the hidden-fault study (round 2).

Ten in-process "services" hand data to each other:

- CustomerService: profiles, spend, tiers (a tier changes later discounts);
- PriceCache and Pricing: a price cache with a time to live, line prices,
  bulk and promo discounts, price changes that invalidate the cache;
- TaxService: regional tax with half-up rounding (used in the order total);
- RiskService: a risk score from the order history and a recent address move;
- Inventory: reservations at order time, commit at dispatch time;
- PaymentService: authorization, capture with retries, refunds, a ledger;
- LoyaltyService: points earned per order, redeemed in later orders;
- FulfillmentQueue and Dispatcher: shipments are queued by an order and
  booked by a LATER "dispatch" request;
- ShippingService: fees at order time, carrier booking at dispatch time;
- Reconciler: compares orders, ledger, shipments and stock and reports
  inconsistencies in a later "reconcile" request.

State is shared between requests (stock, cache, ledger, queue, points), so a
wrong value written by one request can break a later one. Money is in cents
(integers). The workload driver (research/lab/mutation/runner.py, workload
"pipe") puts the request id on every log record and gives a logical clock
(req["t"]). Failures of the simulated remote systems come from the request
plan, so every run is deterministic.

Code style rules for the Joern Python frontend (same as shopflow):
- cross-service calls use a local variable built in the same method;
- log messages are literals, a value only at the end through "... {}".format(x);
- no other calls named info/warning/error/write/print/log/msg/flush;
- no iteration over sets (string hashing is randomized in the runner).
"""

import logging

api_log = logging.getLogger("pipe.api")
customer_log = logging.getLogger("pipe.customer")
price_log = logging.getLogger("pipe.pricing")
tax_log = logging.getLogger("pipe.tax")
risk_log = logging.getLogger("pipe.risk")
stock_log = logging.getLogger("pipe.stock")
pay_log = logging.getLogger("pipe.payment")
loyalty_log = logging.getLogger("pipe.loyalty")
queue_log = logging.getLogger("pipe.queue")
ship_log = logging.getLogger("pipe.shipping")
recon_log = logging.getLogger("pipe.reconcile")

BASE_PRICES = {"kettle": 3900, "mug": 650, "tea": 1200, "lamp": 8900, "desk": 25900,
               "chair": 14900, "pen": 180, "paper": 540}
WEIGHTS = {"kettle": 3, "mug": 1, "tea": 1, "lamp": 4, "desk": 30, "chair": 12, "pen": 0, "paper": 2}
INITIAL_STOCK = {"kettle": 30, "mug": 60, "tea": 80, "lamp": 14, "desk": 6, "chair": 12, "pen": 300,
                 "paper": 90}
TAX_PERCENT = {"north": 8, "south": 5, "east": 12, "west": 0}
TIER_DISCOUNT = {"basic": 0, "silver": 5, "gold": 10}
CUSTOMERS = [
    ("c01", "basic", "north"), ("c02", "basic", "south"), ("c03", "silver", "east"),
    ("c04", "basic", "west"), ("c05", "gold", "north"), ("c06", "basic", "east"),
    ("c07", "silver", "south"), ("c08", "basic", "north"), ("c09", "basic", "west"),
    ("c10", "silver", "north"), ("c11", "basic", "east"), ("c12", "basic", "south"),
]
BLOCKED_CUSTOMER = "c12"
CACHE_TTL = 20
MAX_LINES = 5
MAX_QTY = 8
BULK_QTY = 5
BULK_PERCENT = 3
PROMO_PERCENT = 15
PROMO_MINIMUM = 5000
POINT_VALUE = 10
EARN_DIVISOR = 100
SILVER_SPEND = 30000
GOLD_SPEND = 90000
CAPTURE_RETRIES = 2
REVIEW_AMOUNT = 60000
RISK_LIMIT = 60
MOVE_WINDOW = 30
BATCH_SIZE = 3
MAX_SHIP_TRIES = 2
FREE_SHIPPING_FROM = 20000
HEAVY_WEIGHT = 25
BASE_RATE = 490
REMOTE_SURCHARGE = 300
RATE_PER_KG = 45


class ValidationError(Exception):
    pass


class Blocked(Exception):
    pass


class OutOfStock(Exception):
    pass


class PaymentFailed(Exception):
    pass


class CarrierDown(Exception):
    pass


class CustomerService:
    def __init__(self, customers):
        self.customers = customers

    def profile(self, cid):
        record = self.customers.get(cid)
        if record is None:
            customer_log.warning("unknown customer")
            raise ValidationError("customer")
        if record["blocked"]:
            customer_log.warning("customer blocked")
            raise Blocked(cid)
        return record

    def discount_percent(self, record):
        tier = record["tier"]
        percent = TIER_DISCOUNT.get(tier, 0)
        return percent

    def tier_for(self, spend):
        if spend >= GOLD_SPEND:
            return "gold"
        if spend >= SILVER_SPEND:
            return "silver"
        return "basic"

    def record_spend(self, cid, amount):
        record = self.customers[cid]
        record["spend"] = record["spend"] + amount
        record["orders"] = record["orders"] + 1
        tier = self.tier_for(record["spend"])
        if tier != record["tier"]:
            record["tier"] = tier
            customer_log.info("tier changed to {}".format(tier))
        return record["tier"]

    def move(self, cid, region, now):
        record = self.customers.get(cid)
        if record is None:
            customer_log.warning("move for unknown customer")
            return False
        if region not in TAX_PERCENT:
            customer_log.warning("unsupported region")
            return False
        record["region"] = region
        record["moved_at"] = now
        customer_log.info("customer moved")
        return True


class PriceCache:
    def __init__(self, cache, book):
        self.cache = cache
        self.book = book

    def lookup(self, sku, now):
        entry = self.cache.get(sku)
        if entry is not None and now - entry["at"] < CACHE_TTL:
            return entry["price"]
        price = self.book.get(sku)
        if price is None:
            return None
        self.cache[sku] = {"price": price, "at": now}
        return price

    def invalidate(self, sku):
        if sku in self.cache:
            del self.cache[sku]
            return True
        return False


class Pricing:
    def __init__(self, book, cache):
        self.book = book
        self.cache = cache

    def price_lines(self, lines, now):
        cache = PriceCache(self.cache, self.book)
        priced = []
        for line in lines:
            unit = cache.lookup(line["sku"], now)
            if unit is None:
                price_log.warning("no price for item")
                raise ValidationError("price")
            amount = unit * line["qty"]
            if line["qty"] >= BULK_QTY:
                amount = amount - amount * BULK_PERCENT // 100
            priced.append({"sku": line["sku"], "qty": line["qty"], "unit": unit, "amount": amount})
        return priced

    def subtotal(self, priced):
        total = 0
        for line in priced:
            total = total + line["amount"]
        return total

    def discount(self, subtotal, percent, promo):
        value = subtotal * percent // 100
        if promo == "SPRING":
            if subtotal >= PROMO_MINIMUM:
                value = value + subtotal * PROMO_PERCENT // 100
                price_log.info("promo applied")
            else:
                price_log.info("promo below minimum")
        elif promo:
            price_log.warning("promo code unknown")
        return value

    def reprice(self, sku, price):
        if sku not in self.book:
            price_log.warning("reprice of unknown item")
            return False
        if price <= 0:
            price_log.warning("reprice rejected")
            return False
        self.book[sku] = price
        cache = PriceCache(self.cache, self.book)
        cache.invalidate(sku)
        price_log.info("price changed {}".format(price))
        return True


class TaxService:
    def rate_for(self, region):
        rate = TAX_PERCENT.get(region)
        if rate is None:
            tax_log.warning("no tax rate for region")
            raise ValidationError("region")
        return rate

    def round_half_up(self, value, divisor):
        return (value + divisor // 2) // divisor

    def tax_of(self, amount, region):
        rate = self.rate_for(region)
        if rate == 0:
            return 0
        return self.round_half_up(amount * rate, 100)


class RiskService:
    def score(self, record, amount, now):
        score = 10
        if record["orders"] == 0:
            score = score + 20
        if amount > REVIEW_AMOUNT // 2:
            score = score + 25
        moved = record["moved_at"]
        if moved is not None and now - moved < MOVE_WINDOW:
            score = score + 30
        return score

    def assess(self, record, amount, now):
        score = self.score(record, amount, now)
        if score >= RISK_LIMIT:
            risk_log.warning("order held by risk check {}".format(score))
            return "hold"
        return "pass"


class Inventory:
    def __init__(self, stock, reservations):
        self.stock = stock
        self.reservations = reservations

    def reserve(self, oid, lines):
        taken = []
        for line in lines:
            sku = line["sku"]
            left = self.stock.get(sku, 0)
            if left < line["qty"]:
                stock_log.warning("not enough stock")
                self.restore(taken)
                raise OutOfStock(sku)
            self.stock[sku] = left - line["qty"]
            taken.append({"sku": sku, "qty": line["qty"]})
        self.reservations[oid] = taken
        stock_log.info("reserved lines {}".format(len(taken)))
        return taken

    def restore(self, taken):
        for item in taken:
            sku = item["sku"]
            self.stock[sku] = self.stock.get(sku, 0) + item["qty"]
        return len(taken)

    def release(self, oid):
        taken = self.reservations.pop(oid, None)
        if taken is None:
            stock_log.warning("no reservation to release")
            return 0
        count = self.restore(taken)
        stock_log.info("reservation released")
        return count

    def holds(self, oid):
        return oid in self.reservations

    def commit(self, oid):
        taken = self.reservations.get(oid)
        if taken is None:
            return False
        del self.reservations[oid]
        return True

    def restock(self, sku, qty):
        if sku not in self.stock:
            stock_log.warning("restock of unknown item")
            return 0
        self.stock[sku] = self.stock[sku] + qty
        stock_log.info("restocked")
        return self.stock[sku]

    def negative_items(self):
        bad = []
        for sku in sorted(self.stock):
            if self.stock[sku] < 0:
                bad.append(sku)
        return bad


class PaymentService:
    def __init__(self, ledger):
        self.ledger = ledger

    def gateway_call(self, attempt, plan):
        if attempt <= plan["capture_failures"]:
            raise PaymentFailed("timeout")
        return "ok"

    def authorize(self, card, amount):
        if card == "stolen":
            pay_log.warning("card blocked by issuer")
            raise PaymentFailed("card")
        if amount > REVIEW_AMOUNT:
            pay_log.info("payment needs review")
            return "review"
        return "approved"

    def capture(self, oid, amount, plan):
        attempt = 1
        while attempt <= CAPTURE_RETRIES + 1:
            try:
                self.gateway_call(attempt, plan)
                self.ledger.append({"oid": oid, "kind": "capture", "amount": amount})
                pay_log.info("captured {}".format(amount))
                return attempt
            except PaymentFailed:
                pay_log.warning("capture attempt failed")
            attempt = attempt + 1
        pay_log.error("capture retries exhausted")
        raise PaymentFailed("capture")

    def charge(self, oid, card, amount, plan):
        decision = self.authorize(card, amount)
        self.capture(oid, amount, plan)
        return decision

    def balance_of(self, oid):
        total = 0
        for entry in self.ledger:
            if entry["oid"] == oid:
                total = total + entry["amount"]
        return total

    def balances(self):
        result = {}
        for entry in self.ledger:
            oid = entry["oid"]
            result[oid] = result.get(oid, 0) + entry["amount"]
        return result

    def refund(self, oid, amount):
        paid = self.balance_of(oid)
        if paid < amount:
            pay_log.warning("refund larger than balance")
            amount = paid
        self.ledger.append({"oid": oid, "kind": "refund", "amount": -amount})
        pay_log.info("refunded {}".format(amount))
        return amount


class LoyaltyService:
    def __init__(self, customers):
        self.customers = customers

    def earn(self, cid, amount):
        points = amount // EARN_DIVISOR
        record = self.customers[cid]
        record["points"] = record["points"] + points
        return points

    def preview(self, cid, wanted, limit):
        record = self.customers[cid]
        points = min(wanted, record["points"])
        if points * POINT_VALUE > limit:
            points = limit // POINT_VALUE
        return points

    def redeem(self, cid, points):
        record = self.customers[cid]
        if points <= 0:
            return 0
        record["points"] = record["points"] - points
        loyalty_log.info("points redeemed {}".format(points))
        return points

    def revoke(self, cid, amount):
        record = self.customers[cid]
        points = amount // EARN_DIVISOR
        if points > record["points"]:
            points = record["points"]
        record["points"] = record["points"] - points
        return points

    def balance(self, cid):
        record = self.customers.get(cid)
        if record is None:
            loyalty_log.warning("points for unknown customer")
            return None
        return record["points"]


class ShippingService:
    def __init__(self, shipments):
        self.shipments = shipments

    def rate(self, region, weight):
        base = BASE_RATE
        if region == "east":
            base = base + REMOTE_SURCHARGE
        return base + weight * RATE_PER_KG

    def fee_for(self, region, weight, net):
        if net >= FREE_SHIPPING_FROM:
            return 0
        return self.rate(region, weight)

    def book(self, job, plan):
        if plan["carrier_down"]:
            ship_log.warning("carrier unavailable")
            raise CarrierDown(job["oid"])
        cost = self.rate(job["region"], job["weight"])
        self.shipments[job["oid"]] = {"cost": cost, "status": "booked"}
        ship_log.info("shipment booked {}".format(cost))
        return cost


class FulfillmentQueue:
    def __init__(self, jobs):
        self.jobs = jobs

    def priority_of(self, weight, express):
        priority = 1
        if express:
            priority = priority + 2
        if weight >= HEAVY_WEIGHT:
            priority = priority - 1
        return priority

    def enqueue(self, oid, region, weight, express):
        priority = self.priority_of(weight, express)
        job = {"oid": oid, "region": region, "weight": weight, "priority": priority, "tries": 0}
        self.jobs.append(job)
        queue_log.info("shipment queued")
        return priority

    def next_batch(self, size):
        batch = []
        while self.jobs and len(batch) < size:
            best = 0
            index = 1
            while index < len(self.jobs):
                if self.jobs[index]["priority"] > self.jobs[best]["priority"]:
                    best = index
                index = index + 1
            batch.append(self.jobs.pop(best))
        return batch

    def requeue(self, job):
        job["tries"] = job["tries"] + 1
        if job["tries"] > MAX_SHIP_TRIES:
            queue_log.error("shipment dropped after retries")
            return False
        self.jobs.append(job)
        queue_log.warning("shipment requeued")
        return True


class Dispatcher:
    def __init__(self, jobs, stock, reservations, shipments, orders):
        self.jobs = jobs
        self.stock = stock
        self.reservations = reservations
        self.shipments = shipments
        self.orders = orders

    def ship_one(self, job, plan):
        order = self.orders.get(job["oid"])
        if order is None or order["status"] == "refunded":
            queue_log.warning("skipping cancelled shipment")
            return False
        inventory = Inventory(self.stock, self.reservations)
        if not inventory.holds(job["oid"]):
            queue_log.error("reservation missing at dispatch")
            order["status"] = "broken"
            return False
        shipping = ShippingService(self.shipments)
        try:
            cost = shipping.book(job, plan)
        except CarrierDown:
            queue = FulfillmentQueue(self.jobs)
            queue.requeue(job)
            return False
        inventory.commit(job["oid"])
        order["status"] = "shipped"
        order["shipping_cost"] = cost
        return True

    def run_batch(self, plan):
        queue = FulfillmentQueue(self.jobs)
        batch = queue.next_batch(BATCH_SIZE)
        if not batch:
            queue_log.info("dispatch found no work")
            return 0
        shipped = 0
        for job in batch:
            if self.ship_one(job, plan):
                shipped = shipped + 1
        queue_log.info("dispatch shipped {}".format(shipped))
        return shipped


class Reconciler:
    def __init__(self, orders, ledger, shipments, stock):
        self.orders = orders
        self.ledger = ledger
        self.shipments = shipments
        self.stock = stock

    def expected_paid(self, order):
        if order["status"] == "refunded":
            return order["total"] - order["refunded"]
        return order["total"]

    def check_order(self, oid, order, balances):
        problems = 0
        paid = balances.get(oid, 0)
        if paid != self.expected_paid(order):
            recon_log.error("payment mismatch for order {}".format(oid))
            problems = problems + 1
        if order["status"] == "shipped" and oid not in self.shipments:
            recon_log.error("shipped order without shipment {}".format(oid))
            problems = problems + 1
        if order["status"] == "broken":
            recon_log.error("order stuck {}".format(oid))
            problems = problems + 1
        return problems

    def run(self):
        payments = PaymentService(self.ledger)
        balances = payments.balances()
        problems = 0
        for oid in sorted(self.orders):
            order = self.orders[oid]
            problems = problems + self.check_order(oid, order, balances)
        for oid in sorted(balances):
            if oid not in self.orders and balances[oid] != 0:
                recon_log.error("payment without order {}".format(oid))
                problems = problems + 1
        inventory = Inventory(self.stock, {})
        negative = inventory.negative_items()
        if negative:
            recon_log.error("negative stock items {}".format(len(negative)))
            problems = problems + len(negative)
        if problems:
            recon_log.warning("reconciliation found problems {}".format(problems))
        else:
            recon_log.info("reconciliation clean")
        return problems


class Checkout:
    def __init__(self, customers, book, cache, stock, reservations, ledger, jobs, orders):
        self.customers = customers
        self.book = book
        self.cache = cache
        self.stock = stock
        self.reservations = reservations
        self.ledger = ledger
        self.jobs = jobs
        self.orders = orders

    def validate_lines(self, lines):
        if not lines:
            api_log.warning("empty order")
            raise ValidationError("empty")
        if len(lines) > MAX_LINES:
            api_log.warning("too many lines")
            raise ValidationError("lines")
        merged = {}
        for line in lines:
            sku = line["sku"]
            if line["qty"] <= 0 or line["qty"] > MAX_QTY:
                api_log.warning("quantity out of range")
                raise ValidationError("qty")
            merged[sku] = merged.get(sku, 0) + line["qty"]
        result = []
        for sku in sorted(merged):
            result.append({"sku": sku, "qty": merged[sku]})
        return result

    def weight_of(self, priced):
        weight = 0
        for line in priced:
            weight = weight + WEIGHTS.get(line["sku"], 0) * line["qty"]
        return weight

    def totals(self, priced, record, req):
        pricing = Pricing(self.book, self.cache)
        subtotal = pricing.subtotal(priced)
        customers = CustomerService(self.customers)
        percent = customers.discount_percent(record)
        discount = pricing.discount(subtotal, percent, req["promo"])
        net = subtotal - discount
        points = 0
        if req["redeem"] > 0:
            loyalty = LoyaltyService(self.customers)
            points = loyalty.preview(record["id"], req["redeem"], net // 2)
        net = net - points * POINT_VALUE
        tax = TaxService()
        tax_amount = tax.tax_of(net, record["region"])
        weight = self.weight_of(priced)
        shipping = ShippingService({})
        fee = shipping.fee_for(record["region"], weight, net)
        total = net + tax_amount + fee
        price_log.info("order total {}".format(total))
        return {"subtotal": subtotal, "discount": discount, "points": points, "tax": tax_amount,
                "fee": fee, "total": total, "weight": weight}

    def quote(self, req, now):
        customers = CustomerService(self.customers)
        record = customers.profile(req["customer"])
        lines = self.validate_lines(req["lines"])
        pricing = Pricing(self.book, self.cache)
        priced = pricing.price_lines(lines, now)
        quote = self.totals(priced, record, req)
        return quote["total"]

    def place(self, req, now):
        customers = CustomerService(self.customers)
        record = customers.profile(req["customer"])
        lines = self.validate_lines(req["lines"])
        pricing = Pricing(self.book, self.cache)
        priced = pricing.price_lines(lines, now)
        quote = self.totals(priced, record, req)
        risk = RiskService()
        if risk.assess(record, quote["total"], now) == "hold":
            raise Blocked(record["id"])
        oid = req["oid"]
        inventory = Inventory(self.stock, self.reservations)
        inventory.reserve(oid, lines)
        payments = PaymentService(self.ledger)
        try:
            decision = payments.charge(oid, req["card"], quote["total"], req["plan"])
        except PaymentFailed:
            inventory.release(oid)
            raise
        loyalty = LoyaltyService(self.customers)
        loyalty.redeem(record["id"], quote["points"])
        loyalty.earn(record["id"], quote["total"])
        customers.record_spend(record["id"], quote["total"])
        status = "paid"
        if decision == "review":
            status = "review"
        self.orders[oid] = {"customer": record["id"], "total": quote["total"], "fee": quote["fee"],
                            "status": status, "refunded": 0, "lines": lines}
        queue = FulfillmentQueue(self.jobs)
        queue.enqueue(oid, record["region"], quote["weight"], req["express"])
        return {"status": status, "amount": quote["total"]}


class Platform:
    def __init__(self):
        self.customers = {}
        for cid, tier, region in CUSTOMERS:
            self.customers[cid] = {"id": cid, "tier": tier, "region": region, "points": 0, "spend": 0,
                                   "orders": 0, "moved_at": None, "blocked": cid == BLOCKED_CUSTOMER}
        self.book = dict(BASE_PRICES)
        self.cache = {}
        self.stock = dict(INITIAL_STOCK)
        self.reservations = {}
        self.ledger = []
        self.jobs = []
        self.orders = {}
        self.shipments = {}
        self.clock = 0

    def handle(self, req):
        self.clock = req["t"]
        kind = req["kind"]
        if kind == "order":
            return self.order(req)
        if kind == "quote":
            return self.quote(req)
        if kind == "dispatch":
            return self.dispatch(req)
        if kind == "refund":
            return self.refund(req)
        if kind == "reprice":
            return self.reprice(req)
        if kind == "restock":
            return self.restock(req)
        if kind == "points":
            return self.points(req)
        if kind == "move":
            return self.move(req)
        if kind == "reconcile":
            return self.reconcile(req)
        api_log.warning("unknown request kind")
        return {"status": "rejected"}

    def order(self, req):
        api_log.info("order received")
        checkout = Checkout(self.customers, self.book, self.cache, self.stock, self.reservations,
                            self.ledger, self.jobs, self.orders)
        try:
            result = checkout.place(req, self.clock)
        except ValidationError:
            api_log.warning("order rejected: invalid")
            return {"status": "rejected"}
        except Blocked:
            api_log.warning("order rejected: customer blocked")
            return {"status": "rejected"}
        except OutOfStock:
            api_log.warning("order failed: out of stock")
            return {"status": "failed"}
        except PaymentFailed:
            api_log.error("order failed: payment")
            return {"status": "failed"}
        api_log.info("order accepted")
        return result

    def quote(self, req):
        api_log.info("quote requested")
        checkout = Checkout(self.customers, self.book, self.cache, self.stock, self.reservations,
                            self.ledger, self.jobs, self.orders)
        try:
            total = checkout.quote(req, self.clock)
        except ValidationError:
            api_log.warning("quote rejected")
            return {"status": "rejected"}
        except Blocked:
            api_log.warning("quote rejected: customer blocked")
            return {"status": "rejected"}
        return {"status": "quoted", "amount": total}

    def dispatch(self, req):
        api_log.info("dispatch started")
        dispatcher = Dispatcher(self.jobs, self.stock, self.reservations, self.shipments, self.orders)
        shipped = dispatcher.run_batch(req["plan"])
        return {"status": "dispatched", "shipped": shipped, "waiting": len(self.jobs)}

    def refund(self, req):
        api_log.info("refund requested")
        oid = req["order"]
        order = self.orders.get(oid)
        if order is None:
            api_log.warning("refund for unknown order")
            return {"status": "rejected"}
        if order["status"] == "refunded":
            api_log.warning("order already refunded")
            return {"status": "rejected"}
        amount = order["total"]
        shipped = order["status"] == "shipped"
        if shipped:
            amount = amount - order["fee"]
        payments = PaymentService(self.ledger)
        refunded = payments.refund(oid, amount)
        inventory = Inventory(self.stock, self.reservations)
        if shipped:
            for line in order["lines"]:
                inventory.restock(line["sku"], line["qty"])
        else:
            inventory.release(oid)
        loyalty = LoyaltyService(self.customers)
        loyalty.revoke(order["customer"], refunded)
        order["status"] = "refunded"
        order["refunded"] = refunded
        api_log.info("refund completed")
        return {"status": "refunded", "amount": refunded}

    def reprice(self, req):
        pricing = Pricing(self.book, self.cache)
        changed = pricing.reprice(req["sku"], req["price"])
        return {"status": "repriced" if changed else "rejected"}

    def restock(self, req):
        inventory = Inventory(self.stock, self.reservations)
        level = inventory.restock(req["sku"], req["qty"])
        return {"status": "restocked", "level": level}

    def points(self, req):
        loyalty = LoyaltyService(self.customers)
        balance = loyalty.balance(req["customer"])
        if balance is None:
            return {"status": "rejected"}
        api_log.info("points balance {}".format(balance))
        return {"status": "ok", "points": balance}

    def move(self, req):
        customers = CustomerService(self.customers)
        moved = customers.move(req["customer"], req["region"], self.clock)
        return {"status": "moved" if moved else "rejected"}

    def reconcile(self, req):
        api_log.info("reconciliation started")
        reconciler = Reconciler(self.orders, self.ledger, self.shipments, self.stock)
        problems = reconciler.run()
        return {"status": "reconciled", "problems": problems}
