
import google.generativeai as genai
from config import Config
import logging

# Configure logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

import os

class AIService:
    def __init__(self):
        # Read directly from env to support dynamic updates without restart
        self.api_key = os.environ.get('GEMINI_API_KEY', Config.GEMINI_API_KEY)
        self.model_name = os.environ.get('GEMINI_MODEL', Config.GEMINI_MODEL)
        self.is_configured = False
        
        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel(self.model_name)
                self.is_configured = True
                logger.info("AIService initialized with Gemini.")
            except Exception as e:
                logger.error(f"Failed to configure Gemini: {e}")
                self.is_configured = False
        else:
            logger.warning("GEMINI_API_KEY not found in config.")

    def generate_boundary_name(self, cluster_data, context=""):
        """
        Generates a smart name for a boundary cluster.
        Returns None if AI fails, triggering fallback.
        """
        if not self.is_configured:
            return None

        try:
            prompt = f"""
            I have a cluster of homepasses (houses). 
            Context: {context}
            
            Homepass Names:
            {', '.join([h['name'] for h in cluster_data[:10]])}
            
            Task:
            Create a short, descriptive name for this cluster area based on the names or context.
            Prefer street names or landmarks if visible.
            Format: Just the name, no quotes. Max 4 words.
            Language: Indonesia.
            """
            
            response = self.model.generate_content(prompt)
            return response.text.strip().replace('"', '')
            
        except Exception as e:
            logger.error(f"AI Generation Error: {e}")
            return None

    def suggest_cable_route(self, start_point, end_point, context="Suburban"):
        """
        Uses AI to suggest an orthogonal/Manhattan route between two points.
        Returns a list of (lat, lon) tuples or None if failed.
        """
        if not self.is_configured:
            return None
            
        try:
            # We ask for a simple L-shape or Z-shape path
            prompt = f"""
            Task: designated cable route.
            Start: {start_point}
            End: {end_point}
            Context: {context}
            
            Action:
            Generate a list of coordinates (Lat, Lon) that connects Start to End using an orthogonal path (Manhattan distance, 90-degree turns).
            Create 1 or 2 intermediate waypoints to make it look like a street route.
            
            Output Format:
            JSON list of tuples: [[lat1, lon1], [lat2, lon2], ...]
            Include Start and End.
            ONLY JSON.
            """
            
            response = self.model.generate_content(prompt)
            text = response.text.replace('```json', '').replace('```', '').strip()
            
            import json
            points = json.loads(text)
            
            # validasi basic
            if isinstance(points, list) and len(points) >= 2:
                return [(float(p[0]), float(p[1])) for p in points]
                
            return None
            
        except Exception as e:
            logger.error(f"AI Routing Error: {e}")
            return None
