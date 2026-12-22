"""Tests use clearly synthetic fixtures only; not research data."""
import datetime as dt
import json
import pathlib
import sys
import unittest
import numpy as np
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"forecast"))
import turkey_experiment as tr

class TurkeyExperimentTests(unittest.TestCase):
    def setUp(self):
        self.first=dt.date(2026,1,1)
        self.start=tr.utc(self.first)
        self.end=self.start+tr.DAY
        self.raw=dict(zone="TR",unit="gCO₂eq/kWh",flowTraced=True,emissionFactorType="direct",
                      temporalGranularity="hourly",resamplingMethod="NONE",
                      data=[dict(datetime=(self.start+i*tr.HOUR).isoformat(),value=i+200.5) for i in range(24)])
    def read(self):
        return tr.parse_chunk(json.dumps(self.raw).encode(),self.start,self.end)
    def test_hourly_timestamp_and_rounding(self):
        self.assertEqual(self.read(),list(range(201,225)))
    def test_wrong_region(self):
        self.raw["zone"]="GB"
        with self.assertRaises(ValueError):self.read()
    def test_duplicate_and_null(self):
        self.raw["data"][1]["datetime"]=self.raw["data"][0]["datetime"]
        with self.assertRaises(ValueError):self.read()
        self.setUp();self.raw["data"][0]["value"]=None
        with self.assertRaises(ValueError):self.read()
    def test_missing_and_invalid(self):
        self.raw["data"].pop()
        with self.assertRaises(ValueError):self.read()
        self.setUp();self.raw["data"][2]["value"]=-5
        with self.assertRaises(ValueError):self.read()
    def test_no_leakage_and_native_hour_buffer(self):
        values=list(range(24*10));day=self.first+dt.timedelta(days=9);index=9*24
        mutated=values.copy();mutated[index-1:]=[5000]*len(mutated[index-1:])
        a=tr.features(values,self.first,day);b=tr.features(mutated,self.first,day)
        np.testing.assert_array_equal(a[0],b[0]);self.assertEqual(a[1:],b[1:])
        self.assertEqual(a[1][-1],values[index-25])
        self.assertEqual(a[0].shape,(24,17))
    def test_hourly_predictions_not_fabricated_half_hour_values(self):
        row=dict(date="2026-01-09",actual=list(range(24)),daily_naive=[1]*24,weekly_naive=[2]*24,ml=list(range(24)))
        expanded=tr.expand([row])[0]
        for k in ("actual","daily_naive","weekly_naive","ml"):
            self.assertEqual(expanded[k][::2],row[k])
            self.assertEqual(expanded[k][1::2],row[k])
    def test_train_test_split_fixture(self):
        values=[200+(i%24)*3+(i//24)%20 for i in range(24*57)]
        model,n=tr.fit(values,self.first,self.first+38*tr.DAY)
        self.assertEqual(n,30*24)
        rows=tr.evaluate(values,self.first,model,self.first+45*tr.DAY,self.first+52*tr.DAY)
        self.assertEqual(len(rows),7)
        self.assertEqual(tr.metrics(rows)["ml"]["observations"],7*24)

if __name__=="__main__": unittest.main()
