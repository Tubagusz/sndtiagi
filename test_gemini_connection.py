
import unittest
import os
from modules.ai_service import AIService
from dotenv import load_dotenv

# Load env manually to ensure it's picked up
load_dotenv()

class TestGeminiConnection(unittest.TestCase):
    def test_connection(self):
        service = AIService()
        self.assertTrue(service.is_configured, "Service should be configured with valid key")
        
        # Test generation
        print("Testing generation...")
        result = service.generate_boundary_name([{'name': 'RUMAH H. AGUS'}, {'name': 'JL. MERPATI NO 5'}])
        
        print(f"Generated Name: {result}")
        self.assertIsNotNone(result, "Should return a name from API")
        self.assertNotEqual(result, "", "Should not be empty")

if __name__ == '__main__':
    unittest.main()
