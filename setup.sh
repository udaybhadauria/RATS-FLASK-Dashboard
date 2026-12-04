#!/bin/bash

# RATS Dashboard Flask - Installation Script
# Run this on RPi to fully set up the application

set -e  # Exit on any error

echo "=================================================="
echo "🚀 RATS Dashboard Flask - Setup Script"
echo "=================================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Get the directory where script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$SCRIPT_DIR"

echo -e "${YELLOW}📁 App Directory: $APP_DIR${NC}"

# Check if running as root for systemd installation
if [[ $EUID -ne 0 ]]; then
   echo -e "${YELLOW}⚠️  Not running as root. Systemd service setup will require sudo.${NC}"
   SUDO="sudo"
else
   SUDO=""
fi

# Step 1: Update system
echo -e "\n${YELLOW}Step 1: Updating system packages...${NC}"
$SUDO apt-get update -qq

# Step 2: Install Python3 and pip
echo -e "\n${YELLOW}Step 2: Installing Python3 and pip...${NC}"
$SUDO apt-get install -y python3 python3-pip python3-venv curl >/dev/null 2>&1
echo -e "${GREEN}✅ Python3 and pip installed${NC}"

# Step 3: Create virtual environment (optional but recommended)
echo -e "\n${YELLOW}Step 3: Creating Python virtual environment...${NC}"
if [ ! -d "$APP_DIR/venv" ]; then
    python3 -m venv "$APP_DIR/venv"
    echo -e "${GREEN}✅ Virtual environment created${NC}"
else
    echo -e "${GREEN}✅ Virtual environment already exists${NC}"
fi

# Step 4: Activate venv and install requirements
echo -e "\n${YELLOW}Step 4: Installing Python dependencies...${NC}"
source "$APP_DIR/venv/bin/activate"
pip install -q -r "$APP_DIR/requirements.txt"
deactivate
echo -e "${GREEN}✅ Dependencies installed${NC}"

# Step 5: Create systemd service
echo -e "\n${YELLOW}Step 5: Installing systemd service...${NC}"

# Create the service file
SERVICE_FILE="/etc/systemd/system/rats-dashboard.service"

$SUDO tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=RATS Dashboard Flask Application
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/venv/bin/python3 $APP_DIR/app.py
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=rats-dashboard

Environment="FLASK_ENV=production"
Environment="PYTHONUNBUFFERED=1"

[Install]
WantedBy=multi-user.target
EOF

echo -e "${GREEN}✅ Service file installed at $SERVICE_FILE${NC}"

# Step 6: Enable and start service
echo -e "\n${YELLOW}Step 6: Enabling and starting service...${NC}"
$SUDO systemctl daemon-reload
$SUDO systemctl enable rats-dashboard
$SUDO systemctl restart rats-dashboard

sleep 2

# Step 7: Check service status
echo -e "\n${YELLOW}Step 7: Checking service status...${NC}"
if $SUDO systemctl is-active --quiet rats-dashboard; then
    echo -e "${GREEN}✅ Service is running${NC}"
    $SUDO systemctl status rats-dashboard --no-pager
else
    echo -e "${RED}❌ Service failed to start${NC}"
    echo -e "\n${YELLOW}Recent logs:${NC}"
    $SUDO journalctl -u rats-dashboard -n 20 --no-pager
    exit 1
fi

# Step 8: Display access information
echo -e "\n${GREEN}=================================================="
echo "✅ Installation Complete!"
echo "==================================================${NC}"
echo ""
echo -e "${GREEN}Dashboard URL:${NC} http://localhost:5000"
echo -e "${GREEN}Credentials:${NC} configured in the private .env file"
echo ""
echo -e "${YELLOW}Useful Commands:${NC}"
echo "  View logs:        sudo journalctl -u rats-dashboard -f"
echo "  Stop service:     sudo systemctl stop rats-dashboard"
echo "  Start service:    sudo systemctl start rats-dashboard"
echo "  Restart service:  sudo systemctl restart rats-dashboard"
echo "  Service status:   sudo systemctl status rats-dashboard"
echo ""
echo -e "${GREEN}🚀 The dashboard will auto-start on reboot!${NC}"
echo ""
