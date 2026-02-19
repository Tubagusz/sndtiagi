"""
FTTH AutoCAD Drawing Automation
Flask web application for automated DXF generation from Google Earth KML files.
"""
import os
import json
import time
import queue
import threading
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file, Response

from config import Config
from modules.kml_parser import KMLParser
from modules.dxf_generator import DXFGenerator
from modules.groq_ai import GroqAI
from modules.lisp_generator import LispGenerator

app = Flask(__name__)
app.config.from_object(Config)

# Ensure folders exist
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(Config.OUTPUT_FOLDER, exist_ok=True)

# Store for parsed data and log streams per session
parsed_data_store = {}
log_queues = {}


def get_log_queue(session_id='default'):
    """Get or create a log queue for a session."""
    if session_id not in log_queues:
        log_queues[session_id] = queue.Queue()
    return log_queues[session_id]


def push_log(message, session_id='default'):
    """Push a log message to the session's queue."""
    q = get_log_queue(session_id)
    timestamp = datetime.now().strftime('%H:%M:%S')
    q.put(f'[{timestamp}] {message}')


@app.route('/')
def index():
    """Serve the main page."""
    groq_available = bool(Config.GROQ_API_KEY and Config.GROQ_API_KEY != 'your_groq_api_key_here')
    return render_template('index.html', groq_available=groq_available)


@app.route('/api/upload-kml', methods=['POST'])
def upload_kml():
    """Upload and parse a KML/KMZ file."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ['.kml', '.kmz']:
        return jsonify({'error': 'Only KML and KMZ files are supported'}), 400
    
    push_log(f'📂 Uploading file: {file.filename}')
    
    # Save uploaded file
    filepath = os.path.join(Config.UPLOAD_FOLDER, file.filename)
    file.save(filepath)
    push_log(f'✅ File saved: {file.filename}')
    
    # Parse KML
    try:
        push_log('🔍 Parsing KML file...')
        parser = KMLParser()
        data = parser.parse_file(filepath)
        
        # Store parsed data
        session_id = 'default'
        parsed_data_store[session_id] = data
        parsed_data_store[session_id]['source_file'] = file.filename
        
        push_log(f'✅ Parsed {data["summary"]["total_placemarks"]} placemarks and {data["summary"]["total_routes"]} routes')
        
        return jsonify({
            'success': True,
            'filename': file.filename,
            'summary': data['summary'],
            'placemarks': data['placemarks'],
            'routes': [
                {
                    'name': r['name'],
                    'type': r['type'],
                    'folder': r['folder'],
                    'num_points': len(r['coordinates']),
                }
                for r in data['routes']
            ],
            'folders': data['folders'],
        })
        
    except Exception as e:
        push_log(f'❌ Error parsing KML: {str(e)}')
        return jsonify({'error': f'Failed to parse KML: {str(e)}'}), 500


@app.route('/api/generate-dxf', methods=['POST'])
def generate_dxf():
    """Generate DXF file from parsed KML data."""
    session_id = 'default'
    data = parsed_data_store.get(session_id)
    
    if not data:
        return jsonify({'error': 'No KML data loaded. Please upload a KML file first.'}), 400
    
    # Get project info from request
    body = request.get_json() or {}
    project_info = {
        'name': body.get('project_name', 'FTTH Project'),
        'location': body.get('location', '-'),
        'designer': body.get('designer', '-'),
        'scale': body.get('scale', '1:1'),
    }
    scale = float(body.get('dxf_scale', 1.0))
    
    try:
        push_log('🏗️ Starting DXF generation...')
        
        generator = DXFGenerator(
            project_name=project_info['name'],
            scale=scale,
        )
        generator.set_log_callback(lambda msg: push_log(msg))
        
        output_path = generator.generate(data, project_info=project_info)
        
        # Store output path for download
        parsed_data_store[session_id]['output_file'] = output_path
        
        filename = os.path.basename(output_path)
        push_log(f'🎉 DXF file ready: {filename}')
        
        return jsonify({
            'success': True,
            'filename': filename,
            'download_url': f'/api/download/{filename}',
        })
        
    except Exception as e:
        push_log(f'❌ Error generating DXF: {str(e)}')
        return jsonify({'error': f'Failed to generate DXF: {str(e)}'}), 500


@app.route('/api/generate-lisp', methods=['POST'])
def generate_lisp():
    """Generate AutoLISP (.lsp) script from parsed KML data."""
    session_id = 'default'
    data = parsed_data_store.get(session_id)
    
    if not data:
        return jsonify({'error': 'No KML data loaded. Please upload a KML file first.'}), 400
    
    try:
        push_log('📜 Starting AutoLISP generation...')
        
        generator = LispGenerator()
        generator.set_log_callback(lambda msg: push_log(msg))
        
        output_path = generator.generate(data)
        
        parsed_data_store[session_id]['lisp_file'] = output_path
        
        filename = os.path.basename(output_path)
        push_log(f'🎉 AutoLISP file ready: {filename}')
        
        return jsonify({
            'success': True,
            'filename': filename,
            'download_url': f'/api/download/{filename}',
        })
        
    except Exception as e:
        push_log(f'❌ Error generating AutoLISP: {str(e)}')
        return jsonify({'error': f'Failed to generate AutoLISP: {str(e)}'}), 500


@app.route('/api/ai-analyze', methods=['POST'])
def ai_analyze():
    """Run GROQ AI analysis on the parsed KML data."""
    session_id = 'default'
    data = parsed_data_store.get(session_id)
    
    if not data:
        return jsonify({'error': 'No KML data loaded. Please upload a KML file first.'}), 400
    
    body = request.get_json() or {}
    analysis_type = body.get('type', 'full')  # full, odp_placement, materials
    
    try:
        push_log('🤖 Starting AI analysis...')
        
        ai = GroqAI()
        ai.set_log_callback(lambda msg: push_log(msg))
        
        if analysis_type == 'odp_placement':
            result = ai.suggest_odp_placement(data)
        elif analysis_type == 'materials':
            result = ai.estimate_materials(data)
        else:
            result = ai.analyze_network(data)
        
        return jsonify(result)
        
    except Exception as e:
        push_log(f'❌ AI analysis error: {str(e)}')
        return jsonify({'error': str(e)}), 500


@app.route('/api/download/<filename>')
def download_file(filename):
    """Download a generated DXF file."""
    filepath = os.path.join(Config.OUTPUT_FOLDER, filename)
    if not os.path.exists(filepath):
        return jsonify({'error': 'File not found'}), 404
    
    return send_file(
        filepath,
        as_attachment=True,
        download_name=filename,
    )


@app.route('/api/logs')
def stream_logs():
    """SSE endpoint for real-time log streaming."""
    def generate():
        q = get_log_queue('default')
        while True:
            try:
                message = q.get(timeout=30)
                yield f'data: {json.dumps({"message": message})}\n\n'
            except queue.Empty:
                # Send heartbeat to keep connection alive
                yield f'data: {json.dumps({"heartbeat": True})}\n\n'
    
    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
        }
    )


@app.route('/api/status')
def api_status():
    """API health check."""
    return jsonify({
        'status': 'ok',
        'groq_configured': bool(Config.GROQ_API_KEY and Config.GROQ_API_KEY != 'your_groq_api_key_here'),
        'groq_model': Config.GROQ_MODEL,
    })


if __name__ == '__main__':
    print('\n' + '='*60)
    print('  🔌 FTTH AutoCAD Drawing Automation')
    print('  📍 http://127.0.0.1:5000')
    print('='*60 + '\n')
    app.run(debug=True, host='127.0.0.1', port=5000, threaded=True)
