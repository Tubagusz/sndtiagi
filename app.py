"""
Flask web app for KML Converter.
Provides a web UI for uploading KML files and downloading converted CSV or Excel.
"""

from flask import Flask, render_template, request, make_response, jsonify, send_file
from KmlToCsv import convert_kml_data, rows_to_csv_string, rows_to_excel_bytes
from KmlToDxf import kml_to_dxf_bytes
from HomepassDbGenerator import parse_kml_to_excel
from PoleGenerator import generate_poles
from BoundaryGenerator import BoundaryGenerator
from KmlRenamer import process_kml_renaming

import os
import io
import uuid
import time


# DWG Automation Imports
from modules.kml_parser import KMLParser
from modules.dxf_generator import DXFGenerator
from modules.groq_ai import GroqAI
from modules.lisp_generator import LispGenerator
from modules.rule_manager import RuleManager
from modules.template_manager import TemplateManager
import queue
import json
from datetime import datetime
from flask import Response
from modules.api_settings import update_env_variable, get_env_variable

from config import Config

app = Flask(__name__)

app.config.from_object(Config)

# Ensure folders exist
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(Config.OUTPUT_FOLDER, exist_ok=True)

# Basic in-memory store: { token: { 'csv': <str>, 'excel': <bytes>, 'dxf': <bytes>, 'base_name': <str> } }
data_store = {}

# DWG Automation Stores
parsed_data_store = {}
log_queues = {}
rule_manager = RuleManager()
template_manager = TemplateManager()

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
    groq_available = bool(Config.GROQ_API_KEY and Config.GROQ_API_KEY != 'your_groq_api_key_here')
    gemini_key = get_env_variable('GEMINI_API_KEY')
    has_gemini = bool(gemini_key and len(gemini_key) > 5)
    return render_template('index_modern.html', groq_available=groq_available, has_gemini=has_gemini)

@app.route('/api/settings', methods=['POST'])
def update_settings():
    data = request.get_json()
    gemini_key = data.get('gemini_api_key')
    
    if gemini_key is not None:
        success, msg = update_env_variable('GEMINI_API_KEY', gemini_key)
        if not success:
            return jsonify({'error': msg}), 500
            
    return jsonify({'success': True})

@app.route('/convert', methods=['POST'])
def convert():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    
    file = request.files['file']
    output_format = request.form.get('format', 'excel')  # 'csv', 'excel', 'dxf'

    if not file or file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    if not file.filename.lower().endswith('.kml'):
        return jsonify({'error': 'File must be a .kml'}), 400

    try:
        start_time = time.time()
        file_content = file.read() # bytes
        file_size = len(file_content)
        base_name = os.path.splitext(file.filename)[0]

        # Parse KML
        rows = convert_kml_data(file_content)
        
        # Flatten for preview (first 50)
        flat_rows = rows
        preview = []
        for row in flat_rows[:50]:
            coords = row['coordinates']
            # Just take first point for preview if multiple
            lat, lon = (coords[0], coords[1]) if coords else ('', '')
            preview.append({
                'name': row['name'],
                'folder': row['folder'],
                'lat': lat, 
                'lon': lon
            })

        # Generate outputs
        csv_string = rows_to_csv_string(rows)
        excel_bytes = rows_to_excel_bytes(rows)
        dxf_bytes = kml_to_dxf_bytes(rows)

        elapsed = round(time.time() - start_time, 2)

        # Store for download
        token = str(uuid.uuid4())
        data_store[token] = {
            'csv': csv_string,
            'excel': excel_bytes,
            'dxf': dxf_bytes,
            'base_name': base_name
        }

        # Calculate output size based on requested format
        if output_format == 'csv':
            out_size = len(csv_string.encode('utf-8'))
        elif output_format == 'dxf':
            out_size = len(dxf_bytes)
        else:
            out_size = len(excel_bytes)

        return jsonify({
            'success': True,
            'token': token,
            'total_rows': len(flat_rows),
            'total_placemarks': len(rows),
            'file_size_kb': round(file_size / 1024, 2),
            'output_size_kb': round(out_size / 1024, 2),
            'elapsed_seconds': elapsed,
            'preview': preview
        })

    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500


@app.route('/download/<token>')
def download(token):
    fmt = request.args.get('format', 'excel')

    if token not in data_store:
        return jsonify({'error': 'Download expired or invalid'}), 404

    entry = data_store[token]

    if fmt == 'csv':
        buffer = io.BytesIO(entry['csv'].encode('utf-8'))
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype='text/csv',
            as_attachment=True,
            download_name=entry['base_name'] + '.csv'
        )
    elif fmt == 'dxf':
        buffer = io.BytesIO(entry['dxf'])
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype='application/dxf',
            as_attachment=True,
            download_name=entry['base_name'] + '.dxf'
        )
    else:
        buffer = io.BytesIO(entry['excel'])
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=entry['base_name'] + '.xlsx'
        )

@app.route('/generate_homepass_db', methods=['POST'])
def generate_kp_db():
    if 'kml_file' not in request.files:
        return jsonify({'error': 'KML file is required'}), 400
        
    kml_file = request.files['kml_file']
    
    if kml_file.filename == '':
        return jsonify({'error': 'No selected KML file'}), 400
        
    try:
        raw_data = kml_file.read()
        print(f"[HOMEPASS DEBUG] Raw data size: {len(raw_data)} bytes")
        print(f"[HOMEPASS DEBUG] First 200 bytes: {raw_data[:200]}")
        
        # Generate DB — pass raw bytes, let parser handle encoding
        result = parse_kml_to_excel(raw_data)
        
        # Check if result is an error string
        if isinstance(result, str):
            return jsonify({'error': result}), 500
            
        excel_bytes = result
        
        # Store
        token = str(uuid.uuid4())
        base_name = os.path.splitext(kml_file.filename)[0] + "_HOMEPASS_DB"
        
        data_store[token] = {
            'excel_bytes': excel_bytes,
            'base_name': base_name
        }
        
        return jsonify({
            'success': True, 
            'token': token
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/download_homepass_db/<token>')
def download_kp_db(token):
    if token not in data_store:
        return jsonify({'error': 'Expired'}), 404
        
    entry = data_store[token]
    buffer = io.BytesIO(entry['excel_bytes'])
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=entry['base_name'] + '.xlsx'
    )


@app.route('/generate_poles', methods=['POST'])
def generate_poles_route():
    if 'kml_file' not in request.files:
        return jsonify({'error': 'KML file is required'}), 400

    kml_file = request.files['kml_file']
    if kml_file.filename == '':
        return jsonify({'error': 'No selected KML file'}), 400

    try:
        distance = float(request.form.get('distance', 50))
        prefix = request.form.get('prefix', 'TE')
        angle = float(request.form.get('angle_threshold', 25))

        raw_data = kml_file.read()
        result = generate_poles(raw_data, distance_m=distance,
                                pole_prefix=prefix, angle_threshold=angle)

        if isinstance(result, str) and result.startswith('Error:'):
            return jsonify({'error': result}), 500

        # Store KML result
        token = str(uuid.uuid4())
        base_name = os.path.splitext(kml_file.filename)[0] + "_POLES"
        data_store[token] = {
            'kml_result': result,
            'base_name': base_name
        }

        # Count poles
        pole_count = result.count('<Placemark>')

        return jsonify({
            'success': True,
            'token': token,
            'pole_count': pole_count
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/download_poles/<token>')
def download_poles(token):
    if token not in data_store:
        return jsonify({'error': 'Expired'}), 404

    entry = data_store[token]
    buffer = io.BytesIO(entry['kml_result'].encode('utf-8'))
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype='application/vnd.google-earth.kml+xml',
        as_attachment=True,
        download_name=entry['base_name'] + '.kml'
    )

@app.route('/generate_boundaries', methods=['POST'])
def generate_boundaries_route():
    if 'kml_file' not in request.files:
        return jsonify({'error': 'KML file is required'}), 400

    kml_file = request.files['kml_file']
    if kml_file.filename == '':
        return jsonify({'error': 'No selected KML file'}), 400

    try:
        use_ai = request.form.get('use_ai') == 'true'

        raw_data = kml_file.read()
        
        # Initialize
        bg = BoundaryGenerator()
        # Set logger
        bg.set_log_callback(lambda msg: push_log(msg))
        
        push_log("🏁 Starting Boundary Generation...")
        
        # 1. Parse Input
        push_log("📂 Parsing KML file...")
        homepasses, zones = bg.parse_input_kml(raw_data)
        if not homepasses:
            return jsonify({'error': 'No Homepasses found in KML'}), 400
            
        # 2. Generate (returns KML string and GeoJSON dict)
        push_log(f"⚡ Generating boundaries for {len(homepasses)} homepasses...")
        if use_ai:
            push_log("🤖 AI Optimization Enabled")
            
        result, result_geojson = bg.create_kml_output(homepasses, zones, use_ai=use_ai)

        if result.startswith('Error:'):
            return jsonify({'error': result}), 500

        # Store KML result
        token = str(uuid.uuid4())
        base_name = os.path.splitext(kml_file.filename)[0] + "_BOUNDARIES"
        data_store[token] = {
            'kml_result': result,
            'base_name': base_name
        }
        
        
        # Count boundaries
        boundary_count = result.count('<Folder><name>Boundary') + result.count('<Folder><name>Cluster')

        return jsonify({
            'success': True,
            'token': token,
            'boundary_count': boundary_count,
            'geojson': result_geojson
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/download_boundaries/<token>')
def download_boundaries(token):
    if token not in data_store:
        return jsonify({'error': 'Expired'}), 404

    entry = data_store[token]
    buffer = io.BytesIO(entry['kml_result'].encode('utf-8'))
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype='application/vnd.google-earth.kml+xml',
        as_attachment=True,
        download_name=entry['base_name'] + '.kml'
    )





@app.route('/rename_kml', methods=['POST'])
def rename_kml_route():
    if 'kml_file' not in request.files:
        return jsonify({'error': 'KML file is required'}), 400

    kml_file = request.files['kml_file']
    if kml_file.filename == '':
        return jsonify({'error': 'No selected KML file'}), 400

    try:
        raw_data = kml_file.read()
        
        # Process renaming
        result_kml, count = process_kml_renaming(raw_data)

        # Store KML result
        token = str(uuid.uuid4())
        base_name = os.path.splitext(kml_file.filename)[0] + "_RENAMED"
        data_store[token] = {
            'kml_result': result_kml,
            'base_name': base_name
        }

        return jsonify({
            'success': True,
            'token': token,
            'renamed_count': count
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/download_renamed/<token>')
def download_renamed(token):
    if token not in data_store:
        return jsonify({'error': 'Expired'}), 404

    entry = data_store[token]
    buffer = io.BytesIO(entry['kml_result'].encode('utf-8'))
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype='application/vnd.google-earth.kml+xml',
        as_attachment=True,
        download_name=entry['base_name'] + '.kml'
    )


# ==========================================
# DWG Automation Routes
# ==========================================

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
    fetch_roads = body.get('fetch_roads', False)
    use_ai = body.get('use_ai', False)
    
    push_log(f'DEBUG: DXF Gen Params - Scale: {scale}, FetchRoads: {fetch_roads}, AI: {use_ai}')
    
    try:
        push_log('🏗️ Starting DXF generation...')
        
        generator = DXFGenerator(
            project_name=project_info['name'],
            scale=scale,
        )
        generator.set_log_callback(lambda msg: push_log(msg))
        
        output_path = generator.generate(data, project_info=project_info, fetch_roads=fetch_roads, use_ai=use_ai)
        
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
    
    body = request.get_json() or {}
    fetch_roads = body.get('fetch_roads', False)
    
    try:
        push_log('📜 Starting AutoLISP generation...')
        
        generator = LispGenerator()
        generator.set_log_callback(lambda msg: push_log(msg))
        
        output_path = generator.generate(data, fetch_roads=fetch_roads)
        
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


# ==========================================
# Rule Management Routes
# ==========================================

@app.route('/rules')
def rules_editor():
    """Render the Rules Manager page."""
    current_rules = rule_manager.load_rules()
    return render_template('rules.html', rules=json.dumps(current_rules, indent=4))

@app.route('/api/rules', methods=['POST'])
def save_rules():
    """Save updated rules."""
    try:
        new_rules = request.get_json()
        success, msg = rule_manager.save_rules(new_rules)
        if success:
            return jsonify({'success': True, 'message': msg})
        else:
            return jsonify({'error': msg}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==========================================
# Template Management Routes
# ==========================================

@app.route('/api/templates', methods=['GET'])
def list_templates():
    return jsonify(template_manager.get_templates())

@app.route('/api/templates', methods=['POST'])
def save_template():
    data = request.get_json()
    name = data.get('name')
    rules = data.get('rules')
    success, msg = template_manager.save_template(name, rules)
    if success:
        return jsonify({'success': True, 'message': msg})
    return jsonify({'error': msg}), 400

@app.route('/api/templates/<template_id>/load', methods=['POST'])
def load_template_route(template_id):
    rules = template_manager.load_template(template_id)
    # Save these as current rules effectively
    rule_manager.save_rules(rules) 
    return jsonify({'success': True, 'rules': rules})

@app.route('/api/templates/<template_id>', methods=['DELETE'])
def delete_template(template_id):
    success, msg = template_manager.delete_template(template_id)
    if success:
        return jsonify({'success': True, 'message': msg})
    return jsonify({'error': msg}), 400


@app.route('/api/logs')
def stream_logs():
    """SSE endpoint for real-time log streaming."""
    def generate():
        q = get_log_queue('default')
        while True:
            try:
                message = q.get(timeout=30)
                yield f'data: {json.dumps({"message": message})}\\n\\n'
            except queue.Empty:
                # Send heartbeat to keep connection alive
                yield f'data: {json.dumps({"heartbeat": True})}\\n\\n'
    
    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
        }
    )


if __name__ == '__main__':
    print("=" * 50)
    print("  KML Converter (CSV & Excel)")
    print("  Open: http://127.0.0.1:5000")
    print("=" * 50)
    app.run(debug=True, port=5000, threaded=True)

