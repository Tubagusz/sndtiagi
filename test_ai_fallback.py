
import unittest
from unittest.mock import MagicMock, patch
from modules.ai_service import AIService
from BoundaryGenerator import BoundaryGenerator

class TestAIFallback(unittest.TestCase):
    def test_ai_service_fallback(self):
        # 1. Initialize Service without Key (Simulation)
        with patch('config.Config.GEMINI_API_KEY', ''):
            service = AIService()
            self.assertFalse(service.is_configured)
            
            # Should return None safely
            result = service.generate_boundary_name([{'name': 'Test'}])
            self.assertIsNone(result)

    def test_boundary_generator_fallback(self):
        # 2. Test Generator Fallback Logic
        bg = BoundaryGenerator()
        
        # Mock AI Service to fail
        bg.ai_service.generate_boundary_name = MagicMock(return_value=None)
        bg.groq_ai.is_available = MagicMock(return_value=False) # Disable Groq too
        
        cluster = [{'name': 'RUMAH 01', 'lat': 0, 'lon': 0}]
        
        # Should return None (which upstream logic handles by using "Boundary N")
        result = bg.generate_boundary_name_ai(cluster)
        self.assertIsNone(result)

if __name__ == '__main__':
    unittest.main()
