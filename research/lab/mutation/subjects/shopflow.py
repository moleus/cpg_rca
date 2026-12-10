"""Small in-process order system: the second subject of the mutation lab.

Four "services" (Catalog, Inventory, Payments, Shipping) and a Gateway call
each other in one process. The workload driver (research/lab/mutation/runner.py)
sets the request id of every log record; the services only log constant
messages or messages with one trailing value. Failures of the simulated remote
providers come from the request plan, so every run is deterministic.

Code style rules for the Joern Python frontend (keep them when you edit):
- cross-service calls use a local variable built in the same method
  (``inventory = Inventory(self.stock)`` then ``inventory.reserve(...)``);
  Joern resolves this pattern, but it does not resolve calls on fields;
- log messages are literals, values only at the end through ``"... {}".format(x)``;
- no other calls named info/warning/error/write/print/log/msg/flush.
"""

import logging

gateway_log = logging.getLogger("shop.gateway")
catalog_log = logging.getLogger("shop.catalog")
inventory_log = logging.getLogger("shop.inventory")
payment_log = logging.getLogger("shop.payment")
shipping_log = logging.getLogger("shop.shipping")

PRICES = {"apple": 3, "bread": 4, "cheese": 12, "wine": 25, "lamp": 140, "phone": 600}
WEIGHTS = {"apple": 1, "bread": 1, "cheese": 2, "wine": 3, "lamp": 9, "phone": 2}
INITIAL_STOCK = {"apple": 40, "bread": 30, "cheese": 12, "wine": 10, "lamp": 4, "phone": 3}
MAX_QUANTITY = 5
MAX_PAYMENT_ATTEMPTS = 3
REVIEW_LIMIT = 900
FREE_SHIPPING_FROM = 100
COUPON_MINIMUM = 50


class ValidationError(Exception):
    pass


class OutOfStock(Exception):
    pass


class ProviderError(Exception):
    pass


class PaymentDeclined(Exception):
    pass


class ShippingUnavailable(Exception):
    pass


class Catalog:
    def __init__(self, prices):
        self.prices = prices

    def check_items(self, items):
        if not items:
            catalog_log.warning("cart is empty")
            raise ValidationError("empty")
        for item in items:
            sku = item["sku"]
            qty = item["qty"]
            if sku not in self.prices:
                catalog_log.warning("unknown item in cart")
                raise ValidationError("sku")
            if qty <= 0 or qty > MAX_QUANTITY:
                catalog_log.warning("item quantity out of range")
                raise ValidationError("qty")
        catalog_log.info("cart validated")

    def total(self, items, coupon):
        total = 0
        for item in items:
            price = self.prices[item["sku"]]
            total = total + price * item["qty"]
        if coupon == "SAVE10":
            if total >= COUPON_MINIMUM:
                total = total - total // 10
                catalog_log.info("coupon applied")
            else:
                catalog_log.info("coupon below minimum")
        elif coupon:
            catalog_log.warning("coupon not recognized")
        catalog_log.info("cart total {}".format(total))
        return total


class Inventory:
    def __init__(self, stock):
        self.stock = stock

    def reserve(self, items):
        reserved = []
        for item in items:
            sku = item["sku"]
            available = self.stock.get(sku, 0)
            if available < item["qty"]:
                inventory_log.warning("insufficient stock")
                self.release(reserved)
                raise OutOfStock(sku)
            self.stock[sku] = available - item["qty"]
            reserved.append(item)
        inventory_log.info("stock reserved")
        return reserved

    def release(self, items):
        if not items:
            return 0
        count = 0
        for item in items:
            sku = item["sku"]
            self.stock[sku] = self.stock.get(sku, 0) + item["qty"]
            count = count + 1
        inventory_log.info("stock released")
        return count


class Payments:
    def __init__(self, max_attempts):
        self.max_attempts = max_attempts

    def provider_call(self, provider, attempt, plan):
        if provider == "primary" and attempt <= plan["primary_failures"]:
            raise ProviderError("primary")
        if provider == "backup" and plan["backup_down"]:
            raise ProviderError("backup")
        return provider

    def authorize(self, card, amount):
        if card == "declined":
            payment_log.warning("card declined by issuer")
            raise PaymentDeclined(card)
        if card == "expired":
            payment_log.warning("card expired")
            raise PaymentDeclined(card)
        if amount > REVIEW_LIMIT:
            payment_log.info("large payment sent to review")
            return "review"
        return "approved"

    def charge(self, card, amount, plan):
        decision = self.authorize(card, amount)
        attempt = 1
        while attempt <= self.max_attempts:
            payment_log.info("charging primary provider")
            try:
                self.provider_call("primary", attempt, plan)
                payment_log.info("primary charge succeeded")
                return decision
            except ProviderError:
                payment_log.warning("primary provider error attempt {}".format(attempt))
            attempt = attempt + 1
        payment_log.warning("primary provider exhausted, trying backup")
        try:
            self.provider_call("backup", 1, plan)
        except ProviderError:
            payment_log.error("backup provider failed")
            raise
        payment_log.info("backup charge succeeded")
        return decision

    def refund(self, amount, plan):
        attempt = 1
        while attempt <= self.max_attempts:
            try:
                self.provider_call("primary", attempt, plan)
                payment_log.info("refund sent")
                return amount
            except ProviderError:
                payment_log.warning("refund attempt failed")
            attempt = attempt + 1
        payment_log.error("refund retries exhausted")
        raise ProviderError("refund")


class Shipping:
    def quote(self, address, weight, plan):
        if not address or len(address) < 5:
            shipping_log.warning("address rejected")
            raise ValidationError("address")
        try:
            price = self.carrier_rate(address, weight, plan)
            shipping_log.info("carrier quote received")
        except ShippingUnavailable:
            price = self.flat_rate(weight)
            shipping_log.warning("carrier unavailable, flat rate used")
        return price

    def carrier_rate(self, address, weight, plan):
        if plan["carrier_down"]:
            raise ShippingUnavailable(address)
        base = 5
        if address.startswith("remote"):
            base = base + 10
        return base + weight // 2

    def flat_rate(self, weight):
        if weight > 20:
            return 30
        return 12


class Gateway:
    def __init__(self):
        self.stock = dict(INITIAL_STOCK)
        self.orders = {}

    def handle(self, req):
        kind = req["kind"]
        if kind == "order":
            return self.place_order(req)
        if kind == "refund":
            return self.refund_order(req)
        if kind == "quote":
            return self.quote(req)
        gateway_log.warning("unknown request kind")
        return {"status": "rejected"}

    def weight_of(self, items):
        weight = 0
        for item in items:
            weight = weight + WEIGHTS[item["sku"]] * item["qty"]
        return weight

    def place_order(self, req):
        gateway_log.info("order received")
        catalog = Catalog(PRICES)
        try:
            catalog.check_items(req["items"])
        except ValidationError:
            gateway_log.warning("order rejected: invalid cart")
            return {"status": "rejected"}
        total = catalog.total(req["items"], req["coupon"])
        shipping = Shipping()
        try:
            fee = shipping.quote(req["address"], self.weight_of(req["items"]), req["plan"])
        except ValidationError:
            gateway_log.warning("order rejected: bad address")
            return {"status": "rejected"}
        if total >= FREE_SHIPPING_FROM:
            fee = 0
            gateway_log.info("free shipping applied")
        inventory = Inventory(self.stock)
        try:
            reserved = inventory.reserve(req["items"])
        except OutOfStock:
            gateway_log.warning("order failed: out of stock")
            return {"status": "failed"}
        payments = Payments(MAX_PAYMENT_ATTEMPTS)
        try:
            decision = payments.charge(req["card"], total + fee, req["plan"])
        except PaymentDeclined:
            inventory.release(reserved)
            gateway_log.warning("order failed: payment declined")
            return {"status": "failed"}
        except ProviderError:
            inventory.release(reserved)
            gateway_log.error("order failed: payment unavailable")
            return {"status": "failed"}
        status = "completed"
        if decision == "review":
            status = "pending_review"
            gateway_log.info("order held for review")
        self.orders[req["rid"]] = {"items": reserved, "amount": total + fee, "refunded": False}
        gateway_log.info("order completed")
        return {"status": status, "amount": total + fee}

    def refund_order(self, req):
        gateway_log.info("refund requested")
        order = self.orders.get(req["order_rid"])
        if order is None:
            gateway_log.warning("refund rejected: unknown order")
            return {"status": "rejected"}
        if order["refunded"]:
            gateway_log.warning("refund rejected: already refunded")
            return {"status": "rejected"}
        payments = Payments(MAX_PAYMENT_ATTEMPTS)
        try:
            amount = payments.refund(order["amount"], req["plan"])
        except ProviderError:
            gateway_log.error("refund failed: provider unavailable")
            return {"status": "failed"}
        inventory = Inventory(self.stock)
        inventory.release(order["items"])
        order["refunded"] = True
        gateway_log.info("refund completed")
        return {"status": "refunded", "amount": amount}

    def quote(self, req):
        gateway_log.info("quote requested")
        catalog = Catalog(PRICES)
        shipping = Shipping()
        try:
            catalog.check_items(req["items"])
            fee = shipping.quote(req["address"], self.weight_of(req["items"]), req["plan"])
        except ValidationError:
            gateway_log.warning("quote rejected")
            return {"status": "rejected"}
        total = catalog.total(req["items"], req["coupon"])
        gateway_log.info("quote ready")
        return {"status": "quoted", "amount": total + fee}
