"""Synthetic, local reference implementation of retail pricing controls."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json

UTC = timezone.utc
NOW = datetime(2026, 12, 21, 5, 0, tzinfo=UTC)
TTL = timedelta(minutes=15)

@dataclass
class SKU:
    sku: str
    price: float
    version: int
    cost: float
    floor: float
    min_margin: float
    auto_eligible: bool
    promotion: bool = False

@dataclass
class Proposal:
    sku: str
    new_price: float
    created: datetime
    competitor_seen: datetime
    base_version: int

class PricingSystem:
    def __init__(self, items):
        self.catalog = {x.sku: x for x in items}
        self.audit = []
        self.queue = {}
        self.quarantined = set()

    def log(self, sku, event, reason):
        self.audit.append({'sku': sku, 'event': event, 'reason': reason})

    def propose(self, sku, competitor_price, now=NOW):
        x = self.catalog[sku]
        # Placeholder for agent tool use: deliberately deterministic and explainable.
        target = round(max(competitor_price, x.floor), 2)
        return Proposal(sku, target, now, now, x.version)

    def check(self, p, now=NOW):
        x = self.catalog[p.sku]  # authoritative operational read
        if p.sku in self.quarantined:
            return 'BLOCK', 'COST_DATA_MISMATCH'
        if now - p.created > TTL or now - p.competitor_seen > TTL:
            return 'EXPIRED', 'STALE_MARKET_OBSERVATION'
        if p.base_version != x.version:
            return 'EXPIRED', 'CATALOG_VERSION_CHANGED'
        if x.promotion:
            return 'BLOCK', 'ACTIVE_PROMOTION'
        if p.new_price < x.floor or p.new_price <= 0:
            return 'BLOCK', 'PRICE_FLOOR'
        margin = (p.new_price - x.cost) / p.new_price
        if margin < x.min_margin:
            return 'BLOCK', 'MIN_MARGIN'
        change = abs(p.new_price / x.price - 1)
        if x.auto_eligible and x.price < 20 and change <= .05:
            return 'AUTO', 'ELIGIBLE'
        return 'REVIEW', 'HUMAN_APPROVAL_REQUIRED'

    def submit(self, p, now=NOW):
        decision, reason = self.check(p, now)
        self.log(p.sku, decision, reason)
        if decision == 'AUTO':
            self.publish(p, now, auto=True)
        elif decision == 'REVIEW':
            # Coalesce: only the newest pending proposal for each SKU.
            self.queue[p.sku] = p
        return decision

    def publish(self, p, now=NOW, auto=False):
        decision, reason = self.check(p, now)
        if decision in ('BLOCK', 'EXPIRED') or (auto and decision != 'AUTO'):
            self.log(p.sku, 'NOT_PUBLISHED', reason)
            return False
        x = self.catalog[p.sku]
        if x.version != p.base_version:  # compare-and-swap guard
            self.log(p.sku, 'NOT_PUBLISHED', 'CAS_CONFLICT')
            return False
        x.price = p.new_price
        x.version += 1
        self.log(p.sku, 'PUBLISHED', 'AUTO' if auto else 'HUMAN_APPROVED')
        return True

    def approve(self, sku, now=NOW):
        p = self.queue.pop(sku)
        # Approval applies to this exact price, SKU and catalog version.
        return self.publish(p, now, auto=False)

    def expire_queue(self, now=NOW):
        for sku, p in list(self.queue.items()):
            status, reason = self.check(p, now)
            if status in ('EXPIRED', 'BLOCK'):
                self.queue.pop(sku)
                self.log(sku, 'QUEUE_REMOVED', reason)


def demo():
    sys = PricingSystem([
        SKU('LONGTAIL-01', 18, 1, 12, 15, .20, True),
        SKU('PREMIUM-02', 45, 1, 28, 35, .20, False),
        SKU('COST-03', 18, 1, 17, 16, .20, True),
    ])
    print('auto:', sys.submit(sys.propose('LONGTAIL-01', 17.50)))
    print('review:', sys.submit(sys.propose('PREMIUM-02', 44)))
    sys.expire_queue(NOW + timedelta(hours=4))
    print('queue after 4 hours:', list(sys.queue))
    print('blocked:', sys.submit(sys.propose('COST-03', 17.50)))
    print(json.dumps(sys.audit, indent=2))

if __name__ == '__main__':
    demo()
