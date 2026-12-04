#!/usr/bin/env python3
"""
Debug script to list all files on WebDAV server
"""
import os
from pathlib import Path
import requests
from requests.auth import HTTPBasicAuth
import re
import urllib3
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / '.env')

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def list_all_webdav_files():
    """List ALL files from WebDAV"""
    webdav_url = os.getenv('WEBDAV_URL', '').rstrip('/')
    username = os.getenv('WEBDAV_USERNAME', '')
    password = os.getenv('WEBDAV_PASSWORD', '')

    if not webdav_url or not username or not password:
        print('Missing WEBDAV_URL, WEBDAV_USERNAME, or WEBDAV_PASSWORD in environment')
        return
    
    # File type configurations (matching app.py)
    file_configs = {
        'RATS_RESULTS': {
            'path': '/',
            'pattern': r'RATS_RESULTS_',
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
    
    print("🔍 Fetching WebDAV directory listings...\n")
    print("="*60)
    
    for file_type, config in file_configs.items():
        try:
            list_url = f'{webdav_url}{config["path"]}'
            print(f"\n📂 {config['description']}")
            print(f"   URL: {list_url}")
            print(f"   Pattern: {config['pattern']}")
            
            response = requests.get(
                list_url,
                auth=HTTPBasicAuth(username, password),
                verify=False,
                timeout=10
            )
            
            if response.status_code != 200:
                print(f"   ❌ WebDAV returned {response.status_code}")
                continue
            
            # Find all href entries
            hrefs = re.findall(r'href="([^"]*)"', response.text)
            
            # Filter by pattern
            matching_files = []
            for href in hrefs:
                if href.endswith('/') or not href.strip():
                    continue
                
                filename = href.split('/')[-1]
                if re.search(config['pattern'], filename, re.IGNORECASE):
                    matching_files.append(filename)
            
            if matching_files:
                print(f"   ✅ Found {len(matching_files)} files:")
                for f in matching_files[:10]:  # Show first 10
                    print(f"      • {f}")
                if len(matching_files) > 10:
                    print(f"      ... and {len(matching_files) - 10} more")
            else:
                print(f"   ⚠️  No files found matching pattern")
        
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
    
    print("\n" + "="*60)
    print("✅ Debug complete!\n")

if __name__ == '__main__':
    list_all_webdav_files()
