import unittest
from unittest.mock import patch, MagicMock
import pandas as pd
import datetime
from etl import TradeGapETL

class TestTradeGapETL(unittest.TestCase):

    def setUp(self):
        # Mock environment variables for init
        with patch.dict('os.environ', {'COMTRADE_API_KEY': 'test_key', 'DATABASE_URL': 'sqlite:///:memory:'}):
            with patch('etl.TradeGapETL.load_config', return_value={'792': 'TUR', '643': 'RUS'}):
                self.etl = TradeGapETL()

    def test_clean_and_validate_data(self):
        # Mock API Response Data
        mock_data = {
            'data': [
                {
                    'period': '2023',
                    'reporterCode': '792', # TUR
                    'partnerCode': '643', # RUS
                    'flowCode': 'X', # Export
                    'cmdCode': '123456',
                    'primaryValue': 1000.50
                },
                {
                    'period': '2023',
                    'reporterCode': '792', 
                    'partnerCode': '643',
                    'flowCode': 'M', # Import
                    'cmdCode': '654321',
                    'primaryValue': 500.25
                }
            ]
        }

        # Run clean_and_validate_data
        df = self.etl.clean_and_validate_data(mock_data)

        # Assertions
        self.assertFalse(df.empty)
        self.assertEqual(len(df), 2)
        
        # Check column renaming and existence
        self.assertIn('reporter_iso', df.columns)
        self.assertIn('primary_value_usd', df.columns)
        
        # Check flow code mapping/preservation
        self.assertEqual(df.iloc[0]['flow_code'], 'X')
        self.assertEqual(df.iloc[1]['flow_code'], 'M')
        
        # Check ISO mapping
        self.assertEqual(df.iloc[0]['reporter_iso'], 'TUR')
        
        # Check values
        self.assertEqual(df.iloc[0]['primary_value_usd'], 1000.50)

    @patch('etl.requests.get')
    def test_fetch_data_success(self, mock_get):
        # Setup mock response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'data': []}
        mock_get.return_value = mock_response

        # Run fetch
        result = self.etl.fetch_data('792', '643')

        # Verify
        self.assertIsNotNone(result)
        self.assertEqual(result, {'data': []})
        mock_get.assert_called_once()

    def test_pydantic_validation_failure(self):
        # Data with invalid flow code 'Z'
        bad_data = {
            'data': [
                {
                    'period': '2023',
                    'reporterCode': '792',
                    'partnerCode': '643',
                    'flowCode': 'Z', 
                    'cmdCode': '123456',
                    'primaryValue': 100
                }
            ]
        }
        
        df = self.etl.clean_and_validate_data(bad_data)
        # Should be empty because the row fails validation
        self.assertTrue(df.empty)

if __name__ == '__main__':
    unittest.main()
