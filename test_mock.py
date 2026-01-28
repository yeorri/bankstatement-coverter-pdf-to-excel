
import unittest
from unittest.mock import MagicMock, patch
import pandas as pd
from converter import BankStatementConverter

class TestConverter(unittest.TestCase):
    @patch('converter.convert_from_path')
    @patch('converter.pytesseract')
    def test_process_flow(self, mock_tess, mock_pdf):
        # Use real image to satisfy cv2
        from PIL import Image
        mock_image = Image.new('RGB', (500, 500), color='white')
        mock_pdf.return_value = [mock_image]
        
        # Mock OCR data for layout analysis (header finding)
        # return dict with 'text', 'left', 'top' ...
        mock_tess.image_to_data.return_value = {
            'text': ['거래일자', 'noise', '거래금액'],
            'left': [10, 50, 200],
            'top': [100, 100, 100],
            'width': [50, 50, 50],
            'height': [20, 20, 20]
        }
        
        # Mock OCR string for column data
        def side_effect_image_to_string(image, lang=None, config=None):
            # If config has digits whitelist (amount), return number
            if 'whitelist' in config:
                return "10,000\n20.000"
            return "2025-01-01\n2025-01-02"
            
        mock_tess.image_to_string.side_effect = side_effect_image_to_string
        
        # Init Converter
        conv = BankStatementConverter("dummy.pdf", {'거래일자': 's', '거래금액': 'i'})
        
        # Run
        df = conv.process()
        
        # Verify
        self.assertIsInstance(df, pd.DataFrame)
        self.assertIn('거래일자', df.columns)
        self.assertIn('거래금액', df.columns)
        # Check integer conversion logic
        print(df)
        self.assertEqual(df.iloc[0]['거래금액'], "10000") # Should be cleaned
        
if __name__ == '__main__':
    unittest.main()
