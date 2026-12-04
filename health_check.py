#!/usr/bin/env python3
"""
RATS Dashboard Health Check Script
Checks all aspects of the project and provides a comprehensive summary
"""
import os
import sys
import subprocess
import platform
import requests
import urllib3
from pathlib import Path
from datetime import datetime
import json
import io
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / '.env')

# Force UTF-8 output on Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Suppress SSL warnings for WebDAV checks
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Colors for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(text):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.ENDC}\n")

def print_ok(text):
    print(f"{Colors.OKGREEN}✓{Colors.ENDC} {text}")

def print_warning(text):
    print(f"{Colors.WARNING}⚠{Colors.ENDC} {text}")

def print_fail(text):
    print(f"{Colors.FAIL}✗{Colors.ENDC} {text}")

def print_info(text):
    print(f"{Colors.OKCYAN}ℹ{Colors.ENDC} {text}")

def check_file_exists(filepath, description):
    """Check if a file exists"""
    if Path(filepath).exists():
        print_ok(f"{description}: {filepath}")
        return True
    else:
        print_fail(f"{description} NOT FOUND: {filepath}")
        return False

def check_directory_exists(dirpath, description):
    """Check if a directory exists"""
    if Path(dirpath).exists() and Path(dirpath).is_dir():
        print_ok(f"{description}: {dirpath}")
        return True
    else:
        print_fail(f"{description} NOT FOUND: {dirpath}")
        return False

def check_systemd_service():
    """Check systemd service status (Linux only)"""
    if platform.system() != 'Linux':
        print_info("Systemd service check skipped (not on Linux)")
        return None

    try:
        result = subprocess.run(
            ['systemctl', 'is-active', 'rats-dashboard'],
            capture_output=True,
            text=True,
            timeout=5
        )
        status = result.stdout.strip()

        if status == 'active':
            print_ok(f"Systemd service 'rats-dashboard' is ACTIVE")

            # Get detailed status
            status_result = subprocess.run(
                ['systemctl', 'status', 'rats-dashboard'],
                capture_output=True,
                text=True,
                timeout=5
            )
            return {
                'status': 'active',
                'details': status_result.stdout
            }
        else:
            print_fail(f"Systemd service 'rats-dashboard' is {status}")
            return {'status': status}

    except FileNotFoundError:
        print_warning("systemctl not found (systemd not available)")
        return None
    except Exception as e:
        print_warning(f"Could not check systemd service: {e}")
        return None

def check_virtual_environment():
    """Check Python virtual environment"""
    venv_dir = Path('./venv')
    if not venv_dir.exists():
        print_fail("Virtual environment NOT found: ./venv")
        return False

    print_ok(f"Virtual environment exists: {venv_dir.absolute()}")

    # Check for both Windows (Scripts) and Linux (bin) structure
    # This handles cases where venv was created on one platform and used on another
    python_exe = None
    pip_exe = None

    # Try Windows structure first
    scripts_dir = venv_dir / 'Scripts'
    if scripts_dir.exists():
        python_exe = scripts_dir / 'python.exe'
        pip_exe = scripts_dir / 'pip.exe'

    # Try Linux structure
    bin_dir = venv_dir / 'bin'
    if bin_dir.exists():
        if not python_exe or not python_exe.exists():
            python_exe = bin_dir / 'python'
        if not pip_exe or not pip_exe.exists():
            pip_exe = bin_dir / 'pip'

    if python_exe and python_exe.exists():
        print_ok(f"Python executable: {python_exe}")
    else:
        print_fail(f"Python executable NOT found in venv")
        print_info("Note: You may be using system Python instead of venv")
        return False

    if pip_exe and pip_exe.exists():
        print_ok(f"Pip executable: {pip_exe}")
    else:
        print_fail(f"Pip executable NOT found in venv")
        return False

    return True

def check_dependencies():
    """Check if dependencies are installed in venv"""
    req_file = Path('./requirements.txt')
    if not req_file.exists():
        print_fail("requirements.txt NOT found")
        return False

    print_ok("requirements.txt found")

    # Detect if we're running in venv
    in_venv = hasattr(sys, 'real_prefix') or (
        hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix
    )

    if not in_venv:
        print_warning("Not running in virtual environment - checking system Python")
        print_info("Run with: source venv/bin/activate && python health_check.py")
        print_info("Or use: ./health_check.sh")

    # Try to import key dependencies
    dependencies = {
        'Flask': 'flask',
        'Flask-CORS': 'flask_cors',
        'requests': 'requests',
        'Werkzeug': 'werkzeug',
        'urllib3': 'urllib3'
    }

    missing = []
    for display_name, module_name in dependencies.items():
        try:
            __import__(module_name)
            print_ok(f"{display_name} installed")
        except ImportError:
            print_fail(f"{display_name} NOT installed")
            missing.append(display_name)

    if missing:
        print_warning(f"Missing dependencies: {', '.join(missing)}")
        if not in_venv:
            print_info("Dependencies may be installed in venv but not in system Python")
        return False
    else:
        print_ok("All dependencies installed")
        return True

def check_webdav_connectivity():
    """Check WebDAV server connectivity"""
    webdav_url = os.getenv('WEBDAV_URL', '').rstrip('/')
    username = os.getenv('WEBDAV_USERNAME', '')
    password = os.getenv('WEBDAV_PASSWORD', '')

    if not webdav_url or not username or not password:
        print_fail('Missing WEBDAV_URL, WEBDAV_USERNAME, or WEBDAV_PASSWORD in environment')
        return False

    try:
        print_info(f"Testing WebDAV connectivity to {webdav_url}...")
        response = requests.get(
            webdav_url,
            auth=(username, password),
            verify=False,
            timeout=10
        )

        if response.status_code in [200, 207, 301, 302]:
            print_ok(f"WebDAV server reachable (HTTP {response.status_code})")
            return True
        else:
            print_fail(f"WebDAV server returned HTTP {response.status_code}")
            return False

    except requests.exceptions.Timeout:
        print_fail("WebDAV server connection TIMEOUT")
        return False
    except requests.exceptions.ConnectionError:
        print_fail("WebDAV server CONNECTION ERROR")
        return False
    except Exception as e:
        print_fail(f"WebDAV connection error: {e}")
        return False

def check_cache_directory():
    """Check cache directory and contents"""
    cache_dir = Path('./cache/rats-results')

    if not cache_dir.exists():
        print_warning(f"Cache directory not found: {cache_dir}")
        print_info("It will be created on first run")
        return None

    print_ok(f"Cache directory exists: {cache_dir}")

    # Count cached files
    log_files = list(cache_dir.glob('*.log'))
    total_files = len(log_files)
    total_size = sum(f.stat().st_size for f in log_files)

    print_info(f"Cached log files: {total_files}")
    print_info(f"Total cache size: {total_size / (1024*1024):.2f} MB")

    if total_files > 0:
        print_ok(f"Cache contains {total_files} log files")
        return True
    else:
        print_warning("Cache is empty (files will be downloaded on first run)")
        return None

def check_configuration():
    """Check configuration files"""
    print_info("Checking configuration files...")

    checks = [
        ('app.py', 'Main application'),
        ('requirements.txt', 'Dependencies'),
        ('utils/rats_file_manager.py', 'WebDAV file manager'),
        ('utils/device_results_parser.py', 'Log parser'),
        ('utils/wfo_parser.py', 'WFO parser'),
        ('templates/base.html', 'Base template'),
        ('templates/login.html', 'Login template'),
        ('templates/dashboard.html', 'Dashboard template'),
    ]

    all_ok = True
    for filepath, description in checks:
        if not check_file_exists(filepath, description):
            all_ok = False

    return all_ok

def check_port_availability():
    """Check if the application port is available or in use"""
    port = 43201

    try:
        if platform.system() == 'Windows':
            result = subprocess.run(
                ['netstat', '-ano'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if f':{port}' in result.stdout:
                print_warning(f"Port {port} is already in use")
                print_info("Check if the service is already running")
                return False
            else:
                print_ok(f"Port {port} is available")
                return True
        else:
            result = subprocess.run(
                ['lsof', '-i', f':{port}'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                print_warning(f"Port {port} is in use by another process")
                print_info(f"Details: {result.stdout}")
                return False
            else:
                print_ok(f"Port {port} is available")
                return True

    except Exception as e:
        print_warning(f"Could not check port availability: {e}")
        return None

def check_api_health():
    """Check API health endpoint (if service is running)"""
    api_url = 'http://localhost:43201/api/health'

    try:
        print_info(f"Testing API health endpoint: {api_url}")
        response = requests.get(api_url, timeout=5, verify=False)

        if response.status_code == 200:
            data = response.json()
            print_ok(f"API is healthy")
            print_info(f"Status: {data.get('status', 'unknown')}")
            print_info(f"RATS_RESULTS: {data.get('tabs', {}).get('RATS_RESULTS', 0)} files")
            print_info(f"Automatics: {data.get('tabs', {}).get('Automatics', 0)} files")
            print_info(f"WFO: {data.get('tabs', {}).get('WFO', 0)} files")
            return True
        else:
            print_fail(f"API returned HTTP {response.status_code}")
            print_info(f"Response: {response.text[:200]}")
            return False

    except requests.exceptions.ConnectionError as e:
        print_warning("API not reachable (service may not be running)")
        print_info(f"Connection error: {str(e)[:100]}")
        return None
    except requests.exceptions.Timeout:
        print_warning("API request timed out")
        return None
    except Exception as e:
        print_warning(f"API health check error: {e}")
        return None

def check_recent_logs():
    """Check for recent log entries in systemd journal (Linux only)"""
    if platform.system() != 'Linux':
        return None

    try:
        result = subprocess.run(
            ['journalctl', '-u', 'rats-dashboard', '-n', '10', '--no-pager'],
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode == 0:
            print_info("Recent systemd journal entries (last 10 lines):")
            for line in result.stdout.split('\n')[-10:]:
                if line.strip():
                    print(f"  {line}")
            return True
        else:
            print_warning("Could not retrieve systemd logs")
            return None

    except Exception as e:
        print_warning(f"Could not check systemd logs: {e}")
        return None

def generate_summary(results):
    """Generate a summary of all checks"""
    print_header("HEALTH CHECK SUMMARY")

    summary = {
        'timestamp': datetime.now().isoformat(),
        'platform': platform.system(),
        'checks': results
    }

    # Count results
    passed = sum(1 for v in results.values() if v is True)
    failed = sum(1 for v in results.values() if v is False)
    skipped = sum(1 for v in results.values() if v is None)

    print(f"{Colors.BOLD}Overall Status:{Colors.ENDC}")
    print(f"  Passed: {Colors.OKGREEN}{passed}{Colors.ENDC}")
    print(f"  Failed: {Colors.FAIL if failed > 0 else passed}{failed}{Colors.ENDC}")
    print(f"  Skipped: {Colors.WARNING if skipped > 0 else passed}{skipped}{Colors.ENDC}")

    if failed == 0:
        print(f"\n{Colors.OKGREEN}{Colors.BOLD}✓ All checks passed!{Colors.ENDC}")
    else:
        print(f"\n{Colors.FAIL}{Colors.BOLD}✗ {failed} check(s) failed. Review above for details.{Colors.ENDC}")

    # Save summary to file
    summary_file = Path('./health_check_summary.json')
    try:
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2, default=str)
        print_info(f"Summary saved to: {summary_file.absolute()}")
    except Exception as e:
        print_warning(f"Could not save summary to file: {e}")

def main():
    """Main health check function"""
    print_header("RATS DASHBOARD HEALTH CHECK")
    print(f"Platform: {platform.system()} {platform.release()}")
    print(f"Python: {sys.version}")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Warn if running with sudo
    if os.geteuid() == 0:
        print_warning("Running with sudo - this may use system Python instead of venv")
        print_info("Recommended: source venv/bin/activate && python health_check.py")

    results = {}

    # 1. Check systemd service (Linux only)
    print_header("SYSTEMD SERVICE")
    results['systemd_service'] = check_systemd_service()

    # 2. Check virtual environment
    print_header("VIRTUAL ENVIRONMENT")
    results['virtual_environment'] = check_virtual_environment()

    # 3. Check dependencies
    print_header("DEPENDENCIES")
    results['dependencies'] = check_dependencies()

    # 4. Check configuration files
    print_header("CONFIGURATION")
    results['configuration'] = check_configuration()

    # 5. Check WebDAV connectivity
    print_header("WEBDAV CONNECTIVITY")
    results['webdav'] = check_webdav_connectivity()

    # 6. Check cache directory
    print_header("CACHE DIRECTORY")
    results['cache'] = check_cache_directory()

    # 7. Check port availability
    print_header("PORT AVAILABILITY")
    results['port'] = check_port_availability()

    # 8. Check API health (if running)
    print_header("API HEALTH")
    results['api'] = check_api_health()

    # 9. Check recent logs (Linux only)
    if platform.system() == 'Linux':
        print_header("RECENT LOGS")
        results['logs'] = check_recent_logs()

    # Generate summary
    generate_summary(results)

    print_header("HEALTH CHECK COMPLETE")

    # Return exit code based on failures
    failed_count = sum(1 for v in results.values() if v is False)
    sys.exit(1 if failed_count > 0 else 0)

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print_warning("\nHealth check interrupted by user")
        sys.exit(1)
    except Exception as e:
        print_fail(f"\nUnexpected error: {e}")
        sys.exit(1)
