import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'ftth-automation-secret-key')
    GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
    GROQ_MODEL = os.environ.get('GROQ_MODEL', 'llama-3.3-70b-versatile')
    
    # Gemini Settings
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
    GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-2.0-flash')
    
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    OUTPUT_FOLDER = os.path.join(BASE_DIR, 'output')
    
    # DXF Settings
    DXF_VERSION = 'R2010'
    DXF_UNITS = 'meters'
    
    # FTTH Layer Colors (AutoCAD Color Index)
    LAYER_COLORS = {
        'TIANG': 4,           # Cyan
        'KABEL_FEEDER': 1,    # Red
        'KABEL_DISTRIBUSI': 5, # Blue
        'ODP': 3,             # Green
        'ODC': 2,             # Yellow
        'OLT': 6,             # Magenta
        'HOMEPASS_POINT': 6,  # Magenta
        'LABEL': 7,           # White
        'AREA_COVERAGE': 8,   # Gray
        'TITLE_BLOCK': 7,     # White
    }
