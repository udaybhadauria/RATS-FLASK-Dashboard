"""
RATS Dashboard - Flask Edition
Simple, lightweight, no build steps
"""
import os
import re
import sys
import io

# Force UTF-8 output on Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from flask import Flask, render_template, jsonify, request, session, redirect, send_file
from flask_cors import CORS
from dotenv import load_dotenv
from pathlib import Path
from datetime import datetime
import time

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / '.env')

# Add utils to path
sys.path.insert(0, str(BASE_DIR))

from utils.rats_file_manager import RatsFileManager
from utils.device_results_parser import DeviceResultsParser
from utils.wfo_parser import WFOParser

app = Flask(__name__)
CORS(app, supports_credentials=True)
app.secret_key = os.getenv('RATS_FLASK_SECRET_KEY')
RATS_FLASK_ADMIN_USERNAME = os.getenv('RATS_FLASK_ADMIN_USERNAME')
RATS_FLASK_ADMIN_PASSWORD = os.getenv('RATS_FLASK_ADMIN_PASSWORD')

missing_config = [
    name for name, value in {
        'RATS_FLASK_SECRET_KEY': app.secret_key,
        'RATS_FLASK_ADMIN_USERNAME': RATS_FLASK_ADMIN_USERNAME,
        'RATS_FLASK_ADMIN_PASSWORD': RATS_FLASK_ADMIN_PASSWORD
    }.items() if not value
]
if missing_config:
    raise RuntimeError(f"Missing required environment settings: {', '.join(missing_config)}")

ssl_cert_file = os.getenv('RATS_FLASK_SSL_CERT_FILE')
ssl_key_file = os.getenv('RATS_FLASK_SSL_KEY_FILE')
if bool(ssl_cert_file) != bool(ssl_key_file):
    raise RuntimeError('RATS_FLASK_SSL_CERT_FILE and RATS_FLASK_SSL_KEY_FILE must both be set')
if ssl_cert_file and (not Path(ssl_cert_file).is_file() or not Path(ssl_key_file).is_file()):
    raise RuntimeError('Configured HTTPS certificate or private key file does not exist')
ssl_context = (ssl_cert_file, ssl_key_file) if ssl_cert_file else None

# Configure session to work with curl and browsers
app.config['SESSION_COOKIE_SECURE'] = False  # Allow HTTP (not just HTTPS)
app.config['SESSION_COOKIE_HTTPONLY'] = False  # Allow JavaScript access
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # Allow cross-site requests

# Initialize managers
rats_manager = RatsFileManager()
parser = DeviceResultsParser()
wfo_parser = WFOParser()

# Global cache for multiple file types
cache = {
    'RATS_RESULTS': {'results': [], 'last_checked': None, 'checking': False},
    'Automatics': {'results': [], 'last_checked': None, 'checking': False},
    'WFO': {'results': [], 'last_checked': None, 'checking': False}
}

# ============================================================================
# AUTHENTICATION
# ============================================================================

def verify_password(username, password):
    """Verify admin credentials"""
    return username == RATS_FLASK_ADMIN_USERNAME and password == RATS_FLASK_ADMIN_PASSWORD

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Login endpoint"""
    data = request.get_json()
    username = data.get('username', '')
    password = data.get('password', '')
    
    if verify_password(username, password):
        session['authenticated'] = True
        session['user'] = username
        return jsonify({
            'success': True,
            'token': 'flask-token',
            'user': username
        })
    
    return jsonify({'success': False, 'error': 'Invalid credentials'}), 401

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    """Logout endpoint"""
    session.clear()
    return jsonify({'success': True})

def require_auth(f):
    """Decorator to require authentication"""
    def decorated_function(*args, **kwargs):
        if 'authenticated' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# ============================================================================
# CACHE MANAGEMENT
# ============================================================================

def refresh_cache():
    """Refresh the file cache for all file types"""
    # Refresh all file types
    for file_type in ['RATS_RESULTS', 'Automatics', 'WFO']:
        refresh_cache_for_type(file_type)

def refresh_cache_for_type(file_type):
    """Refresh cache for a specific file type"""
    if cache[file_type]['checking']:
        print(f'⏳ {file_type} already checking, skipping...')
        return
    
    cache[file_type]['checking'] = True
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    refresh_start = time.time()
    
    try:
        print(f'\n⏰ [{timestamp}] 🔄 Fetching {file_type} results...')
        
        # List files based on type
        if file_type == 'RATS_RESULTS':
            file_list = rats_manager.list_rats_results_files()
        elif file_type == 'Automatics':
            file_list = rats_manager.list_automatics_files()
        elif file_type == 'WFO':
            file_list = rats_manager.list_wfo_files()
        else:
            file_list = []
        
        if not file_list:
            print(f'⚠️  No {file_type} files found')
            cache[file_type]['results'] = []
            cache[file_type]['last_checked'] = datetime.now()
            return
        
        print(f'📥 Found {len(file_list)} files, downloading...\n')
        
        results = []
        parse_times = []
        
        for file_obj in file_list:
            try:
                file_start = time.time()
                
                # Get filename from dict
                filename = file_obj['filename'] if isinstance(file_obj, dict) else file_obj
                
                # Download
                local_path = rats_manager.download_file(file_obj)
                
                # Read file
                read_start = time.time()
                with open(local_path, 'r') as f:
                    content = f.read()
                read_time = time.time() - read_start
                
                # Parse
                parse_start = time.time()
                if file_type == 'WFO':
                    parsed = wfo_parser.parse_wfo_log(content)
                else:
                    parsed = parser.parse_device_results_log(content)
                parse_time = time.time() - parse_start
                parse_times.append(parse_time)
                
                file_time = time.time() - file_start
                
                if parsed:
                    metadata = parser.extract_metadata_from_filename(filename)
                    branch = parsed.get('branch')
                    build_name = parsed.get('header', {}).get('buildName', '')
                    if not branch:
                        build_name_lower = build_name.lower()
                        if 'sprint' in build_name_lower:
                            branch = 'sprint'
                        elif 'stable' in build_name_lower:
                            branch = 'stable'
                        else:
                            branch = 'N/A'
                    header_mac = parsed.get('header', {}).get('mac', '')
                    if metadata and metadata.get('mac') == 'UNKNOWN' and header_mac:
                        mac = re.sub(r'[^A-F0-9]', '', header_mac, flags=re.IGNORECASE).upper()
                        if len(mac) == 12:
                            metadata['mac'] = mac
                            metadata['macFormatted'] = ':'.join(
                                mac[index:index + 2] for index in range(0, 12, 2)
                            )
                    results.append({
                        'filename': filename,
                        'metadata': metadata,
                        'type': file_type,
                        'branch': branch,
                        **parsed
                    })
                    print(f'✅ {filename} | read:{read_time*1000:.1f}ms parse:{parse_time*1000:.1f}ms')
            except Exception as e:
                filename = file_obj['filename'] if isinstance(file_obj, dict) else file_obj
                print(f'⚠️  {filename}: {str(e)}')
        
        # Sort
        results.sort(key=lambda x: (x['metadata']['date'], x['metadata']['mac']), reverse=True)
        
        cache[file_type]['results'] = results
        cache[file_type]['last_checked'] = datetime.now()
        
        total_time = time.time() - refresh_start
        avg_parse = sum(parse_times) / len(parse_times) if parse_times else 0
        
        print(f'\n✅ Cached {len(results)} {file_type} results')
        print(f'   Total time: {total_time:.2f}s | Avg parse: {avg_parse*1000:.1f}ms\n')
        
    except Exception as e:
        print(f'❌ Error: {str(e)}\n')
    finally:
        cache[file_type]['checking'] = False

# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.route('/api/health', methods=['GET'])
def health():
    """Health check"""
    return jsonify({
        'status': 'ok',
        'tabs': {
            'RATS_RESULTS': len(cache['RATS_RESULTS']['results']),
            'Automatics': len(cache['Automatics']['results']),
            'WFO': len(cache['WFO']['results'])
        }
    })

@app.route('/api/logs/device-results', methods=['GET'])
@require_auth
def get_device_results():
    """Get all cached results for a specific type (list view - minimal data)"""
    start_time = time.time()
    file_type = request.args.get('type', 'RATS_RESULTS')
    
    print(f'\n🚀 GET /api/logs/device-results?type={file_type}')
    
    if file_type not in cache:
        return jsonify({'error': 'Invalid file type'}), 400
    
    if not cache[file_type]['results']:
        print(f'   ⚠️  Cache empty, refreshing...')
        refresh_cache_for_type(file_type)
    
    devices = cache[file_type]['results']
    print(f'   📊 Cache has {len(devices)} devices')
    
    # Format response
    format_start = time.time()
    formatted = []
    
    # Only send minimal data needed for list view (optimized for fast loading)
    for d in devices:
        item = {
            'filename': d['filename'],
            'metadata': d['metadata'],
            'summary': d.get('summary', {}),
            'passRate': d.get('passRate', 0),
            'device_model': d.get('device_model', 'Unknown'),
            'totalStages': d.get('totalStages', 0),
            'passedStages': d.get('passedStages', 0),
            'failedStages': d.get('failedStages', 0),
            'branch': d.get('branch', 'Unknown')
        }
        formatted.append(item)
    
    format_time = time.time() - format_start
    print(f'   ⏱️  Formatting: {format_time*1000:.1f}ms ({len(formatted)} items)')
    
    response = {
        'count': len(formatted),
        'type': file_type,
        'devices': formatted,
        'lastChecked': cache[file_type]['last_checked'].isoformat() if cache[file_type]['last_checked'] else None
    }
    
    total_time = time.time() - start_time
    print(f'   ✅ Total time: {total_time*1000:.1f}ms\n')
    
    return jsonify(response)

@app.route('/api/logs/device-results/<filename>', methods=['GET'])
@require_auth
def get_device_result(filename):
    """Get specific device result"""
    file_type = request.args.get('type', 'RATS_RESULTS')
    
    if file_type not in cache:
        return jsonify({'error': 'Invalid file type'}), 400
    
    result = next((r for r in cache[file_type]['results'] if r['filename'] == filename), None)
    
    if not result:
        return jsonify({'error': 'File not found'}), 404
    
    return jsonify({
        'filename': filename,
        'metadata': result['metadata'],
        'header': result.get('header', {}),
        'summary': result.get('summary', {}),
        'results': result.get('results', []),
        'passRate': result.get('passRate', 0),
        'device_model': result.get('device_model', 'Unknown'),
        'totalStages': result.get('totalStages', 0),
        'passedStages': result.get('passedStages', 0),
        'failedStages': result.get('failedStages', 0),
        'branch': result.get('branch', 'Unknown'),
        'stages': result.get('stages', {}),
        'lan_validations': result.get('lan_validations', {})
    })

@app.route('/api/logs/device-results/by-device/<mac>', methods=['GET'])
@require_auth
def get_device_by_mac(mac):
    """Get results for specific MAC"""
    file_type = request.args.get('type', 'RATS_RESULTS')
    
    if file_type not in cache:
        return jsonify({'error': 'Invalid file type'}), 400
    
    mac_upper = mac.upper()
    
    filtered = [
        r for r in cache[file_type]['results']
        if r.get('metadata', {}).get('mac', '').upper() == mac_upper
    ]
    
    filtered.sort(key=lambda x: x['metadata']['date'], reverse=True)
    
    return jsonify({
        'mac': mac,
        'type': file_type,
        'count': len(filtered),
        'results': [{
            'filename': r['filename'],
            'metadata': r['metadata'],
            'summary': r.get('summary', {}),
            'passRate': r.get('passRate', 0),
            'device_model': r.get('device_model', 'Unknown'),
            'totalStages': r.get('totalStages', 0),
            'passedStages': r.get('passedStages', 0),
            'failedStages': r.get('failedStages', 0)
        } for r in filtered]
    })

@app.route('/api/refresh', methods=['POST'])
@require_auth
def refresh():
    """Manual refresh for all types"""
    refresh_cache()
    return jsonify({
        'status': 'refreshed',
        'RATS_RESULTS': len(cache['RATS_RESULTS']['results']),
        'Automatics': len(cache['Automatics']['results']),
        'WFO': len(cache['WFO']['results'])
    })

@app.route('/api/download/<filename>', methods=['GET'])
@require_auth
def download_file(filename):
    """Download cached log file"""
    try:
        file_type = request.args.get('type', 'RATS_RESULTS')
        cache_dir = rats_manager.cache_dir
        file_path = cache_dir / filename
        
        if not file_path.exists():
            return jsonify({'error': 'File not found'}), 404
        
        # Return file for download
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename,
            mimetype='text/plain'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================================
# WEB PAGES
# ============================================================================

@app.route('/')
def index():
    """Main page"""
    if 'authenticated' not in session:
        return render_template('login.html')
    return render_template('dashboard.html', user=session.get('user', 'User'))

@app.route('/logout')
def logout_page():
    """Logout"""
    session.clear()
    return redirect('/')

# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def server_error(e):
    return jsonify({'error': 'Server error'}), 500

# ============================================================================
# STARTUP
# ============================================================================

if __name__ == '__main__':
    print('\n🚀 RATS Dashboard (Flask Edition)')
    print('=' * 60)
    
    # Initial load
    print('🔄 Loading files on startup...')
    refresh_cache()
    
    port = int(os.getenv('PORT', 43201))
    debug = os.getenv('DEBUG', 'False').lower() == 'true'
    
    scheme = 'https' if ssl_context else 'http'
    print(f'\n✅ Starting on {scheme}://0.0.0.0:{port}')
    print(f'📊 Dashboard: {scheme}://localhost:{port}')
    print(f'🔗 Login username: {RATS_FLASK_ADMIN_USERNAME} (password loaded from environment)\n')
    
    app.run(host='0.0.0.0', port=port, debug=debug, ssl_context=ssl_context)
