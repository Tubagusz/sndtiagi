
import unittest
import os
from modules.api_settings import update_env_variable
from modules.ai_service import AIService

class TestDynamicSettings(unittest.TestCase):
    def test_dynamic_key_update(self):
        # 1. Set Initial Key
        key1 = "TEST_KEY_1"
        update_env_variable('GEMINI_API_KEY', key1)
        
        service1 = AIService()
        self.assertEqual(service1.api_key, key1)
        
        # 2. Update Key
        key2 = "TEST_KEY_2"
        update_env_variable('GEMINI_API_KEY', key2)
        
        # 3. Verify New Service gets New Key
        service2 = AIService()
        self.assertEqual(service2.api_key, key2)
        print("Dynamic Settings Update Verified!")

if __name__ == '__main__':
    unittest.main()
