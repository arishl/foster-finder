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
        r=dict(id='test',price=17,menu='m',hoursURL='https://perryssteakhouse.com/locations/test',hours=[['11:00-21:00']]*7)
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

class TestDiscovery(unittest.TestCase):
    def test_dinner_sections(self):
        from parse import dinner_hours
        week=dinner_hours('DINNER\nMonday – Thursday: 4:00 pm – 9:00 pm\nFriday – Saturday 3:00 pm – 10:00 pm\nSunday 3:00 pm – 9:00 pm\nHAPPY HOUR\nMonday - Friday: 4:00 pm - 6:30 pm')
        self.assertEqual(week[1],['16:00-21:00'])
        self.assertEqual(week[5],['15:00-22:00'])
        self.assertIsNone(dinner_hours('DINNER\nMonday: 4:00 pm – 9:00 pm'))
    def test_menu_links(self):
        from discover import menu_links,evidence
        doc={'links':['https://local.example/dinner','https://local.example/wedding.pdf','https://cdn.getbento.com/desserts.pdf'],
             'structured':[{'hasMenu':{'url':'https://local.example/dolci'},'@type':'MenuItem','name':'Banana’s Foster','offers':{'price':19}}],
             'text':'Bananas Foster Bread Pudding'}
        self.assertEqual(menu_links('https://local.example/',doc),['https://cdn.getbento.com/desserts.pdf','https://local.example/dolci','https://local.example/dinner'])
        self.assertFalse(evidence(doc)['possibleVariation'])
        self.assertEqual(evidence(doc)['priceCandidate'],19)
    def test_branches(self):
        from branches import BASE,discover_branches
        from unittest.mock import patch
        url=BASE+'test/'
        menu=url+'menus/dessertmenu/'
        data={BASE+'location-search/':{'links':[url+'menus/dinnermenu/']},
              url:{'text':'DINNER\nMonday – Saturday: 4:00 pm – 9:00 pm\nSunday 3:00 pm – 9:00 pm',
              'structured':[{'@type':'Restaurant','url':url,'address':{'streetAddress':'1 Test Ave, Chicago, IL 60601'},
                  'geo':{'latitude':41.88,'longitude':-87.6},'hasMenu':[{'name':'Dessert Menu','url':menu}]}]},
              menu:{'text':'Bananas Foster\nDark Rum, Bananas Over Vanilla Ice Cream\n18'}}
        with patch('branches.collect',lambda urls:{u:data[u] for u in urls}):
            self.assertEqual(list(discover_branches(set()))[0]['price'],18)
            self.assertEqual(list(discover_branches({url})),[])
            data[menu]['text']='Bananas Foster Butter Cake $18'
            self.assertEqual(list(discover_branches(set())),[])
    def test_named_price(self):
        from parse import named_price
        name='Bananas Foster French Toast'
        self.assertEqual(named_price('Bananas Foster $11\nBananas Foster French Toast\n$14.95',name),14.95)
        self.assertIsNone(named_price('Bananas Foster French Toast Platter $18',name))
        self.assertIsNone(named_price('Bananas Foster French Toast $18\nBananas Foster French Toast $15',name))
