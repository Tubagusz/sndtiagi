"""
GROQ AI Integration Module
Uses GROQ's fast inference API with LLaMA models to analyze FTTH network designs.
Provides routing optimization, ODP placement suggestions, and material estimation.
"""
import json
from groq import Groq
from config import Config
from modules.ftth_components import COMPONENT_DESCRIPTIONS


class GroqAI:
    """GROQ AI assistant for FTTH network design analysis."""
    
    def __init__(self, api_key=None):
        self.api_key = api_key or Config.GROQ_API_KEY
        self.model = Config.GROQ_MODEL
        self.client = None
        self.log_callback = None
        
        if self.api_key and self.api_key != 'your_groq_api_key_here':
            self.client = Groq(api_key=self.api_key)
    
    def set_log_callback(self, callback):
        """Set a callback function for logging."""
        self.log_callback = callback
    
    def _log(self, message):
        if self.log_callback:
            self.log_callback(message)
    
    def is_available(self):
        """Check if GROQ API is configured and available."""
        return self.client is not None
    
    def analyze_network(self, parsed_data):
        """
        Analyze parsed KML data and provide FTTH design recommendations.
        
        Args:
            parsed_data: dict from KMLParser with 'placemarks', 'routes', 'summary'
            
        Returns:
            dict with AI analysis results
        """
        if not self.is_available():
            return {
                'status': 'unavailable',
                'message': 'GROQ API key belum dikonfigurasi. Silakan set GROQ_API_KEY di file .env',
                'recommendations': [],
            }
        
        self._log('🤖 Mengirim data ke GROQ AI untuk analisis...')
        
        # Prepare context for AI
        summary = parsed_data.get('summary', {})
        placemarks_summary = self._summarize_placemarks(parsed_data.get('placemarks', []))
        routes_summary = self._summarize_routes(parsed_data.get('routes', []))
        
        prompt = self._build_analysis_prompt(summary, placemarks_summary, routes_summary)
        
        try:
            self._log('⏳ Menunggu respons AI...')
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": self._get_system_prompt()
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=2000,
            )
            
            ai_response = response.choices[0].message.content
            self._log('✅ Analisis AI selesai!')
            
            return {
                'status': 'success',
                'analysis': ai_response,
                'model': self.model,
                'usage': {
                    'prompt_tokens': response.usage.prompt_tokens,
                    'completion_tokens': response.usage.completion_tokens,
                    'total_tokens': response.usage.total_tokens,
                }
            }
            
        except Exception as e:
            self._log(f'❌ Error dari GROQ API: {str(e)}')
            return {
                'status': 'error',
                'message': str(e),
                'recommendations': [],
            }
    
    def suggest_odp_placement(self, parsed_data):
        """Ask AI to suggest optimal ODP placement based on network topology."""
        if not self.is_available():
            return {'status': 'unavailable', 'message': 'GROQ API not configured'}
        
        placemarks = parsed_data.get('placemarks', [])
        
        # Extract tiang positions for context
        tiang_positions = [
            {'name': p['name'], 'lat': p['latitude'], 'lng': p['longitude']}
            for p in placemarks if p['type'] == 'tiang'
        ]
        
        prompt = f"""Berdasarkan data jaringan FTTH berikut, sarankan penempatan ODP yang optimal:

Jumlah tiang: {len(tiang_positions)}
Posisi tiang (sample 20 pertama):
{json.dumps(tiang_positions[:20], indent=2)}

Berikan rekomendasi dalam format:
1. Berapa jumlah ODP yang disarankan
2. Di dekat tiang mana sebaiknya ODP ditempatkan
3. Alasan penempatan (coverage area, jumlah homepass, dll)
4. Tipe splitter yang disarankan (1:8, 1:16, 1:32)

Jawab dalam Bahasa Indonesia."""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self._get_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1500,
            )
            
            return {
                'status': 'success',
                'suggestions': response.choices[0].message.content,
            }
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    
    def estimate_materials(self, parsed_data):
        """Ask AI to estimate required materials based on network design."""
        if not self.is_available():
            return {'status': 'unavailable', 'message': 'GROQ API not configured'}
        
        summary = parsed_data.get('summary', {})
        
        prompt = f"""Berdasarkan desain jaringan FTTH berikut, buat estimasi material:

Data Jaringan:
- Total tiang: {summary.get('component_counts', {}).get('tiang', 0)}
- Total ODP: {summary.get('component_counts', {}).get('odp', 0)}
- Total ODC: {summary.get('component_counts', {}).get('odc', 0)}
- Total rute kabel: {summary.get('total_routes', 0)}
- Estimasi panjang kabel: {summary.get('estimated_cable_length_m', 0):.0f} meter

Buat estimasi Bill of Materials (BOM) yang mencakup:
1. Kabel fiber optik (feeder & distribusi) - panjang dalam meter
2. Jumlah ODP dan tipe splitter
3. Jumlah closure/splice
4. Konektor dan accessories
5. Tiang tambahan (jika diperlukan)
6. Estimasi biaya kasar (dalam Rupiah)

Jawab dalam Bahasa Indonesia dengan format tabel."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self._get_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1500,
            )
            
            return {
                'status': 'success',
                'estimation': response.choices[0].message.content,
            }
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    
    def _get_system_prompt(self):
        """System prompt that establishes AI as an FTTH network design expert."""
        components_info = '\n'.join([f"- {k}: {v}" for k, v in COMPONENT_DESCRIPTIONS.items()])
        
        return f"""Kamu adalah ahli desain jaringan FTTH (Fiber To The Home) di Indonesia.
Kamu sangat memahami standar desain FTTH, termasuk:

Komponen Jaringan FTTH:
{components_info}

Keahlianmu mencakup:
- Desain jaringan PON (Passive Optical Network)
- Penempatan ODP, ODC, dan OLT yang optimal
- Routing kabel fiber optik (feeder & distribusi)
- Estimasi material dan biaya
- Standar Telkom Indonesia untuk jaringan FTTH
- Best practices untuk coverage area dan jumlah homepass per ODP

Berikan jawaban yang praktis, detail, dan dalam Bahasa Indonesia.
Gunakan format yang rapi dengan heading, bullet points, dan tabel jika diperlukan."""
    
    def _build_analysis_prompt(self, summary, placemarks_summary, routes_summary):
        """Build the analysis prompt from parsed data."""
        return f"""Analisis desain jaringan FTTH berikut dan berikan rekomendasi:

## Ringkasan Data
- Total titik/placemark: {summary.get('total_placemarks', 0)}
- Total rute kabel: {summary.get('total_routes', 0)}
- Total folder: {summary.get('total_folders', 0)}
- Komponen per tipe: {json.dumps(summary.get('component_counts', {}), indent=2)}
- Rute per tipe: {json.dumps(summary.get('route_counts', {}), indent=2)}
- Estimasi panjang kabel: {summary.get('estimated_cable_length_m', 0):.0f} meter

## Detail Komponen
{placemarks_summary}

## Detail Rute Kabel
{routes_summary}

Berikan analisis mencakup:
1. **Evaluasi Desain**: Apakah desain sudah baik? Ada kekurangan?
2. **Optimasi Routing**: Saran untuk optimasi rute kabel
3. **Penempatan Komponen**: Apakah penempatan ODP/ODC sudah optimal?
4. **Kapasitas**: Estimasi jumlah pelanggan yang bisa dilayani
5. **Estimasi Material**: Perkiraan kebutuhan material utama
6. **Rekomendasi**: Saran perbaikan untuk desain yang lebih efisien

Jawab dalam Bahasa Indonesia."""
    
    def _summarize_placemarks(self, placemarks, max_items=30):
        """Create a summary of placemarks for the AI prompt."""
        if not placemarks:
            return "Tidak ada data titik/placemark."
        
        lines = []
        for pm in placemarks[:max_items]:
            lines.append(
                f"- {pm['name']} (tipe: {pm['type']}, folder: {pm['folder']}, "
                f"koordinat: {pm['latitude']:.6f}, {pm['longitude']:.6f})"
            )
        
        if len(placemarks) > max_items:
            lines.append(f"... dan {len(placemarks) - max_items} titik lainnya")
        
        return '\n'.join(lines)
    
    def _summarize_routes(self, routes, max_items=15):
        """Create a summary of routes for the AI prompt."""
        if not routes:
            return "Tidak ada data rute kabel."
        
        lines = []
        for route in routes[:max_items]:
            num_points = len(route['coordinates'])
            lines.append(
                f"- {route['name']} (tipe: {route['type']}, titik: {num_points}, folder: {route['folder']})"
            )
        
        if len(routes) > max_items:
            lines.append(f"... dan {len(routes) - max_items} rute lainnya")
        
        return '\n'.join(lines)
