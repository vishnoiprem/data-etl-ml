import unittest
from datetime import timedelta
from pricing_agent import PricingSystem, SKU, NOW

class PricingTests(unittest.TestCase):
    def setUp(self):
        self.s = PricingSystem([SKU('A',18,1,12,15,.2,True), SKU('B',45,1,28,35,.2,False)])
    def test_auto_publish(self):
        self.assertEqual(self.s.submit(self.s.propose('A',17.5)), 'AUTO')
        self.assertEqual(self.s.catalog['A'].version, 2)
    def test_review_and_expire(self):
        self.assertEqual(self.s.submit(self.s.propose('B',44)), 'REVIEW')
        self.assertFalse(self.s.approve('B', NOW + timedelta(hours=4)))
    def test_margin_block(self):
        self.s.catalog['A'].cost=17
        self.assertEqual(self.s.submit(self.s.propose('A',17.5)), 'BLOCK')
    def test_version_conflict(self):
        p=self.s.propose('A',17.5)
        self.s.catalog['A'].version += 1
        self.assertFalse(self.s.publish(p, auto=True))

if __name__ == '__main__':
    unittest.main()
