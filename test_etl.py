import unittest
from unittest.mock import patch, MagicMock
import pandas as pd
from etl import clean_data, fetch_trade_data

class TestETL(unittest.TestCase):

    def test_clean_data(self):
        # Mock API Response
        mock_data = {
            'data': [
                {
                    'period': '2023',
                    'reporterISO': 'TUR',
                    'partnerISO': 'RUS',
                    'flowCode': 2, # Export
                    'cmdCode': '123456',
                    'primaryValue': 1000.50
                },
                {
                    'period': '2023',
                    'reporterISO': 'TUR',
                    'partnerISO': 'RUS',
                    'flowCode': 1, # Import
                    'cmdCode': '654321',
                    'primaryValue': 500.25
                }
            ]
        }

        # Run clean_data
        df = clean_data(mock_data)

        # Assertions
        self.assertFalse(df.empty)
        self.assertEqual(len(df), 2)
        
        # Check column renaming
        self.assertIn('reporter_iso', df.columns)
        self.assertIn('primary_value_usd', df.columns)
        
        # Check flow code mapping
        self.assertEqual(df.iloc[0]['flow_code'], 'X')
        self.assertEqual(df.iloc[1]['flow_code'], 'M')
        
        # Check date conversion
        # Pandas datetime.date comparison valid
        self.assertEqual(str(df.iloc[0]['period']), '2023-01-01')

        # Check values
        self.assertEqual(df.iloc[0]['primary_value_usd'], 1000.50)

    @patch('etl.requests.get')
    def test_fetch_trade_data_success(self, mock_get):
        # Setup mock response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'data': []}
        mock_get.return_value = mock_response

        # Run fetch
        result = fetch_trade_data('792', '643', '2023')

        # Verify
        self.assertIsNotNone(result)
        self.assertEqual(result, {'data': []})
        mock_get.assert_called_once()

if __name__ == '__main__':
    unittest.main()
