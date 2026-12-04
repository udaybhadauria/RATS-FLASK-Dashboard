# RATS Dashboard - Flask Edition

Simple, lightweight RATS test results dashboard built with Flask.

## Setup

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run
python app.py
```

## Health Check

Run the health check script to verify everything is working:

```bash
# On Windows
health_check.bat

# Or directly with Python
python health_check.py

# On Linux/RPi
chmod +x health_check.sh
./health_check.sh
```

The health check will verify:
- ✅ Systemd service status (Linux only)
- ✅ Virtual environment setup
- ✅ Python dependencies
- ✅ Configuration files
- ✅ WebDAV connectivity
- ✅ Cache directory status
- ✅ Port availability
- ✅ API health endpoint (if running)
- ✅ Recent systemd logs (Linux only)

Results are saved to `health_check_summary.json` for automated monitoring.

## Access

- URL: http://localhost:5000
- Login credentials are configured in the local `.env` file.
- API: http://localhost:5000/api/logs/device-results

## Features

- ✅ Automatic WebDAV file discovery (every 5 minutes)
- ✅ Parse RATS_RESULTS_*.log files
- ✅ Professional dashboard UI with Tailwind CSS
- ✅ Authentication & session management
- ✅ Real-time statistics
- ✅ Device detail view with test results
- ✅ No build steps, no Node.js dependencies
- ✅ Fast startup, minimal overhead

## Deployment on RPi

```bash
# Clone repository
git clone <repo> ~/rats-dashboard-flask
cd ~/rats-dashboard-flask

# Create a private environment file and set its values
cp .env.example .env
chmod 600 .env

# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run
python app.py
```

## API Endpoints

All endpoints require authentication.

- `GET /api/logs/device-results` - Get all RATS results
- `GET /api/logs/device-results/<filename>` - Get specific device result
- `GET /api/logs/device-results/by-device/<mac>` - Get results by MAC
- `POST /api/refresh` - Manual cache refresh

## Structure

```
rats-dashboard-flask/
├── app.py                  # Main Flask app
├── config.py              # Configuration
├── requirements.txt       # Python dependencies
├── utils/
│   ├── rats_file_manager.py      # WebDAV file handling
│   └── device_results_parser.py   # Log parsing
└── templates/
    ├── base.html          # Base template
    ├── login.html         # Login page
    └── dashboard.html     # Main dashboard
```

## Configuration

Copy `.env.example` to `.env` and set `RATS_FLASK_ADMIN_USERNAME`,
`RATS_FLASK_ADMIN_PASSWORD`, `RATS_FLASK_SECRET_KEY`, `WEBDAV_URL`,
`WEBDAV_USERNAME`, and `WEBDAV_PASSWORD`. `RATS_FLASK_TLS_HOST` optionally sets
the DNS name or IP address for the generated server certificate; it defaults to
`10.172.54.147`. Keep `.env` private; it is excluded from Git and Docker build
contexts.

## VM Redeployment

The redeploy helper is kept locally and is not included in this repository.
Copy your private copy to the VM and run it as the dashboard account (not with `sudo`). It reads
`/home/<user>/.env`, stages a fresh `main` checkout, checks TLS and WebDAV access,
then replaces `~/rats-dashboard-flask` and restarts `rats-dashboard.service`.
On success, the old project directory is removed. If validation or startup fails,
the previous project and service are restored. WebDAV is only listed/read; it is
never modified.

```bash
chmod 700 ~/deploy_rats_dashboard.sh
~/deploy_rats_dashboard.sh
```

The helper creates a persistent local CA under `/home/<user>/.rats-dashboard-tls`
and generates a new server certificate for each deployment. Import `ca.crt` into
client trust stores to avoid browser certificate warnings; do not distribute
`ca.key`.
