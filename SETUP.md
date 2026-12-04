# RATS Dashboard Flask - Setup & Deployment

## Quick Start (Manual)

### On Your Local Machine (Windows)
```bash
cd rats-dashboard-flask
cp .env.example .env
# Edit .env with your dashboard and WebDAV settings
python app.py
```
Then open: **http://localhost:43201**

---

## Deploy to RPi

### Method 1: Automated Setup (Recommended)

```bash
# Clone the repository
git clone <repo-url> ~/rats-dashboard-flask
cd ~/rats-dashboard-flask

# Create and secure the local environment file before starting the service
cp .env.example .env
chmod 600 .env
# Edit .env with your dashboard and WebDAV settings

# Run the install script
chmod +x setup.sh
./setup.sh
```

That's it! The script will:
- ✅ Install Python3, pip, and dependencies
- ✅ Create Python virtual environment
- ✅ Install all required packages
- ✅ Create systemd service
- ✅ Enable auto-start on boot
- ✅ Start the service

### Redeploy on the VM

Optionally set `RATS_FLASK_TLS_HOST` in `/home/<user>/.env` to the dashboard's
DNS name or IP; it defaults to `10.172.54.147`. Run the local-only redeploy
script as the dashboard user, without `sudo`; copy it to the VM home directory
first. It requires passwordless or already-cached sudo and creates its own local
CA and server certificate:

```bash
chmod 700 ~/deploy_rats_dashboard.sh
~/deploy_rats_dashboard.sh
```

The script deploys HTTPS on port `43201`, lists WebDAV files using read-only
requests, and rolls back the local app and service if deployment checks fail. It
does not write to or delete anything on WebDAV. It keeps a persistent CA at
`/home/<user>/.rats-dashboard-tls/ca.crt`; trust that certificate on client
devices to avoid browser warnings. Never distribute the CA private key.

### Method 2: Manual Setup

```bash
# Install dependencies
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv curl

# Clone repository
git clone <repo-url> ~/rats-dashboard-flask
cd ~/rats-dashboard-flask

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install requirements
pip install -r requirements.txt
deactivate

# Copy service file
sudo cp rats-dashboard.service /etc/systemd/system/

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable rats-dashboard
sudo systemctl start rats-dashboard
```

---

## Service Management

```bash
# View status
sudo systemctl status rats-dashboard

# View logs (live)
sudo journalctl -u rats-dashboard -f

# View last 50 log lines
sudo journalctl -u rats-dashboard -n 50

# Restart service
sudo systemctl restart rats-dashboard

# Stop service
sudo systemctl stop rats-dashboard

# Start service
sudo systemctl start rats-dashboard
```

---

## Access Dashboard

- **URL**: http://localhost:5000 (or http://<rpi-ip>:5000 from another machine)
- **Credentials**: Set `RATS_FLASK_ADMIN_USERNAME` and `RATS_FLASK_ADMIN_PASSWORD` in `.env`

---

## File Structure

```
rats-dashboard-flask/
├── app.py                      # Main Flask application
├── requirements.txt            # Python dependencies
├── setup.sh                    # Installation script
├── rats-dashboard.service      # Systemd service file
├── README.md                   # This file
├── templates/
│   ├── base.html              # Base template
│   ├── login.html             # Login page
│   └── dashboard.html         # Dashboard page
├── utils/
│   ├── rats_file_manager.py   # WebDAV file handling
│   └── device_results_parser.py # Log file parsing
└── cache/
    └── rats-results/          # Downloaded files cache (auto-created)
```

---

## Features

- 🔐 Secure login with session management
- 📊 Dashboard with RATS test statistics
- 📥 Auto-discover and download files from WebDAV server
- 🔄 Auto-refresh every 5 minutes
- 💾 Local file caching with 5-minute TTL
- 📱 Responsive design with Tailwind CSS
- 🚀 Production-ready systemd service

---

## Troubleshooting

**Service won't start?**
```bash
sudo journalctl -u rats-dashboard -n 50
```

**Permission denied on service file?**
```bash
sudo chmod 644 /etc/systemd/system/rats-dashboard.service
sudo systemctl daemon-reload
```

**Can't connect to WebDAV?**
- Check `WEBDAV_URL`, `WEBDAV_USERNAME`, and `WEBDAV_PASSWORD` in `.env`
- Run `python health_check.py` to verify connectivity

**Dashboard shows no data?**
- Check logs: `sudo journalctl -u rats-dashboard -f`
- Manually trigger refresh: POST to `/api/refresh`

---

## Environment Configuration

The app requires `RATS_FLASK_ADMIN_USERNAME`, `RATS_FLASK_ADMIN_PASSWORD`,
`RATS_FLASK_SECRET_KEY`, `WEBDAV_URL`, `WEBDAV_USERNAME`, and `WEBDAV_PASSWORD`
in a private `.env` file.
