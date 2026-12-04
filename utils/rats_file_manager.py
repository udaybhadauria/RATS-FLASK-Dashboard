"""
RATS File Manager - Download RATS_RESULTS files from WebDAV
"""
import subprocess
import os
from pathlib import Path
from datetime import datetime
import requests
from requests.auth import HTTPBasicAuth
import re
import urllib3
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class RatsFileManager:
    def __init__(self):
        self.webdav_url = os.getenv('WEBDAV_URL', '').rstrip('/')
        self.username = os.getenv('WEBDAV_USERNAME', '')
        self.password = os.getenv('WEBDAV_PASSWORD', '')
        missing_config = [
            name for name, value in {
                'WEBDAV_URL': self.webdav_url,
                'WEBDAV_USERNAME': self.username,
                'WEBDAV_PASSWORD': self.password
            }.items() if not value
        ]
        if missing_config:
            raise RuntimeError(f"Missing required environment settings: {', '.join(missing_config)}")

        self.cache_dir = Path('./cache/rats-results')
        # Cache strategy: Never expire (only download new files, never re-download)
        self.cache_ttl = float('inf')  # Infinite TTL = permanent cache
        
        # File type configurations
        self.file_configs = {
            'RATS_RESULTS': {
                'path': '/',
                'pattern': r'(?:RATS_RESULTS_|_RATS_RESULTS\.log$)',
                'description': 'RATS Results'
            },
            'Automatics': {
                'path': '/automatics_logs/',
                'pattern': r'Automatics_',
                'description': 'Automatics Results'
            },
            'WFO': {
                'path': '/wfo_logs/',
                'pattern': r'WFO_Sprint_',
                'description': 'WFO Results'
            }
        }
        
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def list_files_by_type(self, file_type):
        """List files from WebDAV by type with custom path and pattern"""
        try:
            config = self.file_configs.get(file_type)
            if not config:
                print(f'⚠️  Unknown file type: {file_type}')
                return []
            
            print(f'📡 Listing {config["description"]} from {config["path"]}...')
            
            # Construct URL with custom path
            list_url = f'{self.webdav_url}{config["path"]}'
            
            # Use Python requests for listing (works on all platforms)
            response = requests.get(
                list_url,
                auth=HTTPBasicAuth(self.username, self.password),
                verify=False,
                timeout=10
            )
            
            if response.status_code != 200:
                print(f'⚠️  WebDAV returned {response.status_code} for {list_url}')
                return []
            
            # Parse HTML/XML response for href tags matching pattern
            hrefs = re.findall(rf'href="([^"]*)"', response.text)
            
            # Extract files matching the pattern
            files = []
            for href in hrefs:
                if href.endswith('/') or not href.strip():
                    continue
                
                filename = href.split('/')[-1]
                if filename and re.search(config['pattern'], filename, re.IGNORECASE):
                    # Construct full path
                    if href.startswith('/'):
                        full_href = href
                    else:
                        full_href = f"{config['path']}{href}".replace('//', '/')
                    
                    files.append({
                        'filename': filename,
                        'href': full_href,
                        'path': full_href.rsplit('/', 1)[0] if '/' in full_href else '',
                        'type': file_type
                    })
            
            # Remove duplicates based on filename
            seen = set()
            unique_files = []
            for f in files:
                if f['filename'] not in seen:
                    seen.add(f['filename'])
                    unique_files.append(f)
            
            print(f'✅ Found {len(unique_files)} {file_type} files')
            return unique_files
        
        except Exception as e:
            print(f'❌ Error listing {file_type}: {str(e)}')
            return []
    
    def list_rats_results_files(self):
        """List RATS_RESULTS files from WebDAV"""
        return self.list_files_by_type('RATS_RESULTS')
    
    def list_automatics_files(self):
        """List Automatics files from WebDAV"""
        return self.list_files_by_type('Automatics')
    
    def list_wfo_files(self):
        """List WFO files from WebDAV"""
        return self.list_files_by_type('WFO')
    
    def download_file(self, file_obj):
        """Download file from WebDAV using curl (permanent cache - no re-downloads)
        
        Caching Strategy:
        - If file exists locally → USE IT (never re-download)
        - If file is new → DOWNLOAD IT
        
        Args:
            file_obj: dict with 'filename' and 'href' keys, or just a filename string
        """
        temp_path = None
        try:
            # Handle both dict and string formats
            if isinstance(file_obj, dict):
                filename = file_obj['filename']
                href = file_obj['href']
            else:
                filename = file_obj
                href = filename
            
            local_path = self.cache_dir / filename
            
            # Reuse valid cached files, but retry cached WebDAV error pages.
            if local_path.exists():
                with open(local_path, 'rb') as cached_file:
                    cached_header = cached_file.read(512).lower()
                if b'<html' not in cached_header:
                    file_size = local_path.stat().st_size
                    print(f'📦 Using cached: {filename} ({file_size} bytes)')
                    return str(local_path)
                print(f'⚠️  Cached HTML error page found for {filename}; retrying download')
            
            print(f'📥 Downloading NEW file: {filename}')
            
            # Construct URL
            if href.startswith('/'):
                download_url = f'{self.webdav_url}{href}'
            else:
                download_url = f'{self.webdav_url}/{href.lstrip("/")}'
            
            temp_path = local_path.with_name(f'{local_path.name}.download')
            print(f'   curl -skf -u {self.username}:*** -o "{filename}"')
            
            # Use curl with HTTP failure handling; keep the prior cache until the new file is valid.
            cmd = [
                'curl', '-skf', '-u', f'{self.username}:{self.password}',
                '-o', str(temp_path), download_url
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode != 0:
                raise Exception(f'curl failed: {result.stderr}')
            
            # Verify file was downloaded
            if not temp_path.exists() or temp_path.stat().st_size == 0:
                raise Exception('Downloaded file is empty')

            with open(temp_path, 'rb') as downloaded_file:
                downloaded_header = downloaded_file.read(512).lower()
            if b'<html' in downloaded_header:
                raise Exception('Server returned HTML instead of a result log')

            temp_path.replace(local_path)
            
            print(f'✅ Downloaded: {filename} ({local_path.stat().st_size} bytes)')
            return str(local_path)
        
        except Exception as e:
            if temp_path and temp_path.exists():
                temp_path.unlink()
            print(f'❌ Download error: {str(e)}')
            raise

