# Health Check Usage Guide

## Quick Start

### Linux/RPi (Recommended)
```bash
# Make the script executable (first time only)
chmod +x health_check.sh

# Run health check
./health_check.sh
```

### Manual Method (Linux/RPi)
```bash
# Activate virtual environment
source venv/bin/activate

# Run health check
python health_check.py
```

### Windows
```powershell
# Using batch script
health_check.bat

# Or directly with Python
python health_check.py
```

## Important Notes

### ⚠️ DO NOT run with sudo

**Incorrect:**
```bash
sudo python3 health_check.py  # ❌ Uses system Python, not venv
```

**Correct:**
```bash
./health_check.sh  # ✅ Uses venv Python automatically
# OR
source venv/bin/activate && python health_check.py  # ✅ Uses venv Python
```

### Why Running with sudo is Bad

When you run with `sudo python3`, it uses the **system Python** instead of your virtual environment. This causes:
- False negatives on dependency checks
- Missing packages that are actually installed in venv
- Incorrect environment detection

### What the Script Checks

1. **Systemd Service** - Is the service running? (Linux only)
2. **Virtual Environment** - Does venv exist and is it properly set up?
3. **Dependencies** - Are all required packages installed in venv?
4. **Configuration** - Do all required files exist?
5. **WebDAV Connectivity** - Can we reach the WebDAV server?
6. **Cache Directory** - How many files are cached?
7. **Port Availability** - Is port 43201 available or in use?
8. **API Health** - Is the API responding? (if service is running)
9. **Recent Logs** - Last 10 systemd journal entries (Linux only)

### Understanding the Results

- ✓ **Green check** - Check passed
- ✗ **Red X** - Check failed
- ⚠ **Warning** - Check skipped or needs attention
- ℹ **Info** - Informational message

### Output Files

The script generates:
- **`health_check_summary.json`** - Machine-readable results for automation
- **Console output** - Human-readable colored output

### Troubleshooting

#### Dependencies show as missing
**Problem:** You ran with `sudo python3` instead of using venv
**Solution:** Run `./health_check.sh` or `source venv/bin/activate && python health_check.py`

#### API health check fails
**Problem:** Service may not be running or firewall blocking
**Solution:**
1. Check if service is running: `sudo systemctl status rats-dashboard`
2. Check logs: `sudo journalctl -u rats-dashboard -f`
3. Verify port: `sudo lsof -i :43201`

#### WebDAV connection fails
**Problem:** Network issues or incorrect credentials
**Solution:**
1. Check the configured WebDAV URL and credentials in `.env`, then run `python health_check.py`.
2. Verify credentials in `utils/rats_file_manager.py`
3. Check firewall rules

### Integration with Monitoring

The JSON output can be used with monitoring tools:
```bash
# Run and check exit code
./health_check.sh
if [ $? -eq 0 ]; then
    echo "Health check passed"
else
    echo "Health check failed"
    # Send alert, restart service, etc.
fi
```

### Cron Job for Periodic Checks

Add to crontab for automated health checks:
```bash
# Run health check every 5 minutes
*/5 * * * * /home/pi/rats-dashboard-flask/health_check.sh >> /var/log/rats-health.log 2>&1
```
