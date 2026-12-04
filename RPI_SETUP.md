# RATS Dashboard - RPI Deployment Guide

## Quick Setup on RPI

### Step 1: Clone/Copy to RPI
```bash
# SSH to RPI
ssh pi@<RPI_IP>

# Clone the repository (or copy files)
git clone <repo-url> /home/pi/rats-dashboard
cd /home/pi/rats-dashboard
```

### Step 2: Install Dependencies
```bash
# Install Python 3 and pip
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install requirements
pip install -r requirements.txt
```

### Step 3: Configure for Your Environment
Edit `app.py` and update:
- WebDAV credentials (if needed)
- Port number (default: 43201)
- Host binding (currently 0.0.0.0 - accessible from network)

### Step 4: Run on RPI
```bash
# From rats-dashboard directory
source venv/bin/activate
python app.py
```

### Step 5: Access from Network
On any device (laptop, tablet, phone):
```
http://<RPI_IP>:43201
```

**Get RPI IP:**
```bash
hostname -I
```

---

## Optional: Run as Systemd Service (Auto-start on Boot)

### Create Service File
```bash
sudo nano /etc/systemd/system/rats-dashboard.service
```

### Paste This:
```ini
[Unit]
Description=RATS Dashboard Flask App
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/rats-dashboard
ExecStart=/home/pi/rats-dashboard/venv/bin/python app.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Enable Service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable rats-dashboard
sudo systemctl start rats-dashboard

# Check status:
sudo systemctl status rats-dashboard
```

---

## Troubleshooting

### Connection Issues from Network
- Ensure firewall allows port 43201: `sudo ufw allow 43201`
- Check RPI is listening: `netstat -tuln | grep 43201`
- Test from laptop: `curl http://<RPI_IP>:43201`

### WebDAV Access Issues
- Verify `WEBDAV_URL`, `WEBDAV_USERNAME`, and `WEBDAV_PASSWORD` in `.env`
- Run `python health_check.py` to test WebDAV connectivity without putting credentials in shell history

### Check Logs
```bash
# If running as service:
sudo journalctl -u rats-dashboard -f
```

---

## Updating Dashboard
```bash
# Pull latest changes
cd /home/pi/rats-dashboard
git pull

# Restart service
sudo systemctl restart rats-dashboard
```

---

## Default Credentials
- Set `RATS_FLASK_ADMIN_USERNAME` and `RATS_FLASK_ADMIN_PASSWORD` in the private `.env` file

---

## Production Notes
- Consider using Gunicorn instead of Flask's dev server for production
- Set up SSL/TLS for HTTPS
- Add reverse proxy (Nginx) for better performance
- Enable authentication and API token rotation
- Set up log rotation for cache/logs
