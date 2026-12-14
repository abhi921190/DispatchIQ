import unittest
import pandas as pd
from pipeline import extract, daily
from brief import validate,m

class TestProject(unittest.TestCase):
    def test_join(self):
        self.assertEqual(extract().groupby('booked').size().tolist(),[100]*180)
    def test_capacity(self):
        x=pd.read_csv('predictions.csv')
        self.assertEqual(len(x),3400)
        self.assertTrue((x.late==(x.actual_days>x.promise_days)).all())
        self.assertTrue(x.risk.between(0,1).all())
        self.assertEqual(x.late.sum(),818)
        for k,model,rule in [(20,401,355),(10,249,198)]:
            self.assertEqual(daily(x,x.risk,k).sum(),model)
            self.assertEqual(daily(x,x.rule,k).sum(),rule)
        self.assertEqual(m['caught']-m['baseline'],46)
    def test_outline(self):
        self.assertEqual(validate(['cost','coverage']),['cost','coverage'])
        for bad in [['cost','cost'],['gain','invented'],[],None,'claim']:
            self.assertRaises(ValueError,validate,bad)
if __name__=='__main__':
    unittest.main()
