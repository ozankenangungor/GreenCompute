"""Unit tests for feature availability and chronological model partitions."""
import datetime as dt
import pathlib
import sys
import unittest
import numpy as np
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"forecast"))
import train

class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.values,_=train.load_history()

    def test_no_future_observation_leakage(self):
        day=train.TEST
        origin=train.day_index(day)
        mutated=self.values.copy()
        mutated[origin-1:]=5000
        a=train.predict_inputs(self.values,day)
        b=train.predict_inputs(mutated,day)
        np.testing.assert_array_equal(a[0],b[0])
        self.assertEqual(a[1:],b[1:])

    def test_daily_lag_respects_availability_buffer(self):
        day=train.TEST
        origin=train.day_index(day)
        _,daily,weekly=train.predict_inputs(self.values,day)
        self.assertEqual(daily[:47],self.values[origin-48:origin-1].tolist())
        self.assertEqual(daily[-1],int(self.values[origin-49]))
        self.assertEqual(weekly,self.values[origin-336:origin-288].tolist())

    def test_validation_boundary(self):
        x,y=train.training(self.values,train.VAL)
        end=train.day_index(train.VAL)
        self.assertEqual(len(y),end-8*48)
        np.testing.assert_array_equal(y,self.values[8*48:end])
        self.assertEqual(x.shape,(len(y),len(train.FEATURES)))

    def test_final_training_excludes_entire_test_period(self):
        _,y=train.training(self.values,train.TEST)
        end=train.day_index(train.TEST)
        self.assertEqual(len(y),end-8*48)
        np.testing.assert_array_equal(y,self.values[8*48:end])

    def test_full_test_profile_shape(self):
        x,d,w=train.predict_inputs(self.values,dt.date(2026,12,11))
        self.assertEqual(x.shape,(48,len(train.FEATURES)))
        self.assertEqual(len(d),48);self.assertEqual(len(w),48)

if __name__=="__main__":
    unittest.main()
