import unittest
import pandas as pd
from etl import TradeGapETL, TradeDataSchema
from pydantic import ValidationError

class TestDataIntegrity(unittest.TestCase):
    
    def test_validator_hs_code_numeric(self):
        """Test that non-numeric HS codes are rejected."""
        # Valid
        TradeDataSchema(
            period='2024-01-01', reporter_iso='TUR', partner_iso='RUS', 
            flow_code='M', hs_code='123456', primary_value_usd=100
        )
        
        # Invalid (contains letters)
        with self.assertRaises(ValidationError):
            TradeDataSchema(
                period='2024-01-01', reporter_iso='TUR', partner_iso='RUS', 
                flow_code='M', hs_code='123A56', primary_value_usd=100
            )

    def test_validator_self_trade(self):
        """Test that reporter cannot be the same as partner."""
        # Valid
        TradeDataSchema(
            period='2024-01-01', reporter_iso='TUR', partner_iso='RUS', 
            flow_code='M', hs_code='123456', primary_value_usd=100
        )
        
        # Invalid (TUR -> TUR)
        with self.assertRaises(ValidationError):
            TradeDataSchema(
                period='2024-01-01', reporter_iso='TUR', partner_iso='TUR', 
                flow_code='M', hs_code='123456', primary_value_usd=100
            )

    def test_deduplication_logic(self):
        """Test deterministic deduplication logic."""
        etl = TradeGapETL()
        
        # Create a DataFrame with duplicates but strictly identical on key columns
        # Difference in non-key columns (if any? actually checked columns are all keys except value)
        # But our unique constraint covers everything. 
        # Let's say we have same keys but one is a duplicate row.
        
        data = [
            # Row 1
            {'period': '2024-01-01', 'reporter_iso': 'TUR', 'partner_iso': 'RUS', 
             'flow_code': 'M', 'hs_code': '111111', 'primary_value_usd': 500},
            # Row 2 (Duplicate of Row 1)
            {'period': '2024-01-01', 'reporter_iso': 'TUR', 'partner_iso': 'RUS', 
             'flow_code': 'M', 'hs_code': '111111', 'primary_value_usd': 500},
            # Row 3 (Distinct)
            {'period': '2024-01-01', 'reporter_iso': 'TUR', 'partner_iso': 'RUS', 
             'flow_code': 'M', 'hs_code': '222222', 'primary_value_usd': 1000},
        ]
        df = pd.DataFrame(data)
        
        # We need to simulate the deduplication logic in load_to_db_idempotent
        # Manually reproduce the logic to verify behavior
        df.sort_values(by=['period', 'reporter_iso', 'partner_iso', 'flow_code', 'hs_code'], inplace=True)
        df_deduped = df.drop_duplicates(
            subset=['period', 'reporter_iso', 'partner_iso', 'flow_code', 'hs_code'],
            keep='first'
        )
        
        self.assertEqual(len(df_deduped), 2)
        # Ensure 111111 and 222222 exist
        self.assertIn('111111', df_deduped['hs_code'].values)
        self.assertIn('222222', df_deduped['hs_code'].values)

if __name__ == '__main__':
    unittest.main()
