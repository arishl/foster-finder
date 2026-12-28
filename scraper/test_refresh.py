import unittest
from parse import price,perrys,schema,check_week
from refresh import reconcile,records,validate

class TestRefresh(unittest.TestCase):
    def test_price(self):
        for s in ['Bananas Foster $18','BANANAS FOSTER FOR TWO 18','Bananas Foster\nvanilla ice cream\n$ 18','Bananas Foster\n~18 per person']:
            self.assertEqual(price(s),18)
        for s in ['Bananas Foster Cake $18','Bananas Foster Martini 16','Bananas Foster\n($7 supplement)','Bananas Foster 14\nBananas Foster 22','Bananas Foster\n$0','Bananas Foster French Toast $28']:
            self.assertIsNone(price(s))
    def test_hours(self):
        self.assertIsNone(schema(dict(openingHoursSpecification=[])))
        self.assertIsNone(check_week([['17:00-23:00','18:00-22:00']]*7))
        self.assertEqual(perrys('Sunday - Saturday (DINE-IN & TO-GO)\n11 A.M. - 10 P.M.'),[['11:00-22:00']]*7)
    def test_directory(self):
        validate(records())
    def test_update(self):
        r=dict(price=17,menu='m',hoursURL='https://perryssteakhouse.com/locations/test',hours=[['11:00-21:00']]*7)
        pages={'m':dict(text='Bananas Foster $19'),r['hoursURL']:dict(text='Sunday - Friday (DINE-IN & TO-GO)\n11 A.M. - 9 P.M.\nSaturday (DINE-IN & TO-GO)\n11 A.M. - 10 P.M.')}
        diff,flags=reconcile(r,pages,'2026-01-01')
        self.assertFalse(flags)
        self.assertEqual(r['hours'][6],['11:00-22:00'])
        self.assertEqual(r['price'],19)
        bad=dict(text='',error='403',structured=[])
        diff,flags=reconcile(r,{'m':bad,r['hoursURL']:bad},'2026-01-02')
        self.assertFalse(diff)
        self.assertEqual(r['priceChecked'],'2026-01-01')
        self.assertEqual(r['price'],19)
