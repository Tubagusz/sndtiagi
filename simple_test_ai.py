
import os
from dotenv import load_dotenv
from modules.ai_service import AIService

load_dotenv()

print(f"Key present: {bool(os.environ.get('GEMINI_API_KEY'))}")

try:
    service = AIService()
    print(f"Service Configured: {service.is_configured}")
    
    if service.is_configured:
        print("Attempting generation...")
        result = service.generate_boundary_name([{'name': 'RUMAH H. AGUS'}, {'name': 'JL. MERPATI NO 5'}])
        print(f"Result: {result}")
    else:
        print("Service not configured.")
        
except Exception as e:
    print(f"CRITICAL ERROR: {e}")
