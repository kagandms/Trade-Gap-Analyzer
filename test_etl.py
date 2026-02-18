import unittest
from unittest.mock import patch, MagicMock
import pandas as pd
import datetime
from etl import TradeGapETL


class TestTradeGapETL(unittest.TestCase):

    def setUp(self):
        # Mock environment variables for init
        with patch.dict('os.environ', {'COMTRADE_API_KEY': 'test_key', 'DATABASE_URL': 'sqlite:///:memory:'}):
            with patch('etl.TradeGapETL.load_config', return_value={'792': 'TUR', '643': 'RUS', '051': 'ARM', '076': 'BRA'}):
                self.etl = TradeGapETL()

    # ============================================================
    # TEST #2: M49 Code Normalization
    # ============================================================
    def test_get_iso_from_m49_normalization(self):
        """Test that M49 codes work with and without leading zeros."""
        # Direct match
        self.assertEqual(self.etl.get_iso_from_m49('792'), 'TUR')
        self.assertEqual(self.etl.get_iso_from_m49('643'), 'RUS')
        
        # Padded format in mapping (e.g., "051" -> should match "51")
        self.assertEqual(self.etl.get_iso_from_m49('51'), 'ARM')
        self.assertEqual(self.etl.get_iso_from_m49(51), 'ARM')  # Integer input
        
        # Unpadded input for padded mapping
        self.assertEqual(self.etl.get_iso_from_m49('76'), 'BRA')
        
        # None for missing codes
        self.assertIsNone(self.etl.get_iso_from_m49('999'))

    def test_clean_and_validate_data(self):
        # Mock API Response Data
        mock_data = {
            'data': [
                {
                    'period': '2023',
                    'reporterCode': '792',  # TUR
                    'partnerCode': '643',   # RUS
                    'flowCode': 'X',        # Export
                    'cmdCode': '123456',
                    'primaryValue': 1000.50
                },
                {
                    'period': '2023',
                    'reporterCode': '792', 
                    'partnerCode': '643',
                    'flowCode': 'M',        # Import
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
    @patch('etl.time.sleep', return_value=None)  # Skip sleep for faster tests
    def test_fetch_data_with_retry_success(self, mock_sleep, mock_get):
        """Test successful API fetch."""
        # Setup mock response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'data': []}
        mock_get.return_value = mock_response

        # Run fetch
        result = self.etl.fetch_data_with_retry('792', '643', '2023')

        # Verify
        self.assertIsNotNone(result)
        self.assertEqual(result, {'data': []})
        mock_get.assert_called_once()

    @patch('etl.requests.get')
    @patch('etl.time.sleep', return_value=None)
    def test_fetch_data_with_retry_rate_limit(self, mock_sleep, mock_get):
        """Test rate limit handling with exponential backoff."""
        # First call: 429, Second call: 200
        mock_responses = [
            MagicMock(status_code=429, text='Rate limited'),
            MagicMock(status_code=200, json=MagicMock(return_value={'data': []}))
        ]
        mock_get.side_effect = mock_responses

        # Run fetch - should retry after 429
        result = self.etl.fetch_data_with_retry('792', '643', '2023')

        # Verify
        self.assertIsNotNone(result)
        self.assertEqual(mock_get.call_count, 2)  # Initial + 1 retry
        self.assertEqual(self.etl.metrics['rate_limits_hit'], 1)

    def test_pydantic_validation_failure(self):
        """Test that invalid flow codes are rejected."""
        # Data with invalid flow code 'Z'
        bad_data = {
            'data': [
                {
                    'period': '2023',
                    'reporterCode': '792',
                    'partnerCode': '643',
                    'flowCode': 'Z',  # Invalid
                    'cmdCode': '123456',
                    'primaryValue': 100
                }
            ]
        }
        
        df = self.etl.clean_and_validate_data(bad_data)
        # Should be empty because the row fails validation
        self.assertTrue(df.empty)

    def test_checkpoint_save_load(self):
        """Test checkpoint save and load functionality."""
        import os
        import json
        
        # Save checkpoint
        self.etl.save_checkpoint('2023', 5, 'DEU')
        
        # Load and verify
        checkpoint = self.etl.load_checkpoint()
        self.assertIsNotNone(checkpoint)
        self.assertEqual(checkpoint['current_period'], '2023')
        self.assertEqual(checkpoint['last_country_idx'], 5)
        self.assertEqual(checkpoint['last_country_iso'], 'DEU')
        
        # Cleanup
        self.etl.clear_checkpoint()
        self.assertIsNone(self.etl.load_checkpoint())


if __name__ == '__main__':
    unittest.main()

