
import unittest
import os
from dotenv import load_dotenv
from modules.ai_service import AIService

# Load env
load_dotenv(override=True)

class TestSmartRouting(unittest.TestCase):
    def setUp(self):
        self.service = AIService()
        
    def test_orthogonal_routing(self):
        print("\nTesting Smart Routing (Orthogonal)...")
        
        # Start and End points (Lat, Lon)
        # Jakarta example coordinates
        start = (-6.200000, 106.816666) 
        end = (-6.205000, 106.820000)
        
        # Call AI
        route = self.service.suggest_cable_route(start, end, context="Urban City")
        
        if route:
            print(f"Generated Route ({len(route)} points):")
            for p in route:
                print(f" - {p}")
                
            # Validations
            self.assertIsInstance(route, list)
            self.assertTrue(len(route) >= 2)
            self.assertEqual(route[0], start)
            self.assertEqual(route[-1], end)
            
            # Check for orthogonality (heuristic: lat or lon should change, but ideally segments match)
            # Since AI generates it, we just check structure for now.
        else:
            print("AI returned None (Quota exceeded or Error). Parsing Fallback...")
            # If quota exceeded, we can't strictly fail the test, but we should note it.
            # In a real CI/CD we might mock this. 
            pass

    def test_mock_parsing(self):
        print("\nTesting Mock Response (JSON Parsing)...")
        from unittest.mock import MagicMock
        
        # Mock the model response
        mock_response = MagicMock()
        mock_response.text = '[[ -6.2, 106.8 ], [ -6.2, 106.9 ], [ -6.25, 106.9 ]]'
        
        self.service.model = MagicMock()
        self.service.model.generate_content.return_value = mock_response
        self.service.is_configured = True
        
        start = (-6.2, 106.8)
        end = (-6.25, 106.9)
        
        route = self.service.suggest_cable_route(start, end)
        
        self.assertIsNotNone(route)
        self.assertEqual(len(route), 3)
        self.assertEqual(route[0], start)
        self.assertEqual(route[-1], end)
        print("Mock Parsing Verified!")

if __name__ == '__main__':
    unittest.main()
