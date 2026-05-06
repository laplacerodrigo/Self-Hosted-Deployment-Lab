# Self-Hosted Web App and SaaS Deployment Lab

This project documents a reusable self-hosted deployment environment for publishing web applications and SaaS-style services from a repurposed laptop running Ubuntu Server.

The goal was not to document just one application — but to build a small, practical hosting platform that can be reused for multiple web apps, experiments, dashboards, APIs, and SaaS-style projects.

The first app deployed was a Flask authentication system, but the same infrastructure can be reused for future services built with Python, Node.js, or other web stacks.

---

## Project Goals

- Repurpose old laptop hardware into a Linux server.
- Deploy web applications and SaaS-style services using production-style tooling.
- Publish applications securely without opening router ports.
- Use subdomains for multiple apps under the same domain.
- Keep application databases private on the server.
- Monitor the server from a local desktop app.
- Build a reusable foundation for future web apps, APIs, and SaaS-style projects.

---

## Repository Contents

```text
PROJECT_README.md     Unified documentation for the self-hosted deployment lab
README.md             Server deployment notes
MONITOR_README.md     Desktop monitor notes
main.py               Server Monitor desktop interface
server_client.py      SSH client and remote command collector
requirements.txt      Python dependencies for the monitor
config.example.json   Example monitor connection config
```

---

## Infrastructure Stack

- Ubuntu Server 24.04 LTS
- Python 3
- Flask or other web frameworks
- Gunicorn for Python WSGI apps
- Nginx as reverse proxy
- SQLite for small apps, PostgreSQL recommended for larger multi-user or SaaS-style apps
- systemd for service management
- UFW Firewall
- Cloudflare Tunnel
- Cloudflare DNS
- SSH for administration and monitoring

## Monitor Stack

- Python
- CustomTkinter
- Paramiko
- SSH

---

## General Architecture

```text
Internet
  -> Cloudflare
  -> Cloudflare Tunnel
  -> Ubuntu Server on repurposed laptop
  -> Nginx reverse proxy
  -> App service running locally
  -> App database or storage
```

Multiple subdomains can be routed to different local services:

```text
app1.example.com      -> Nginx -> 127.0.0.1:8000
app2.example.com      -> Nginx -> 127.0.0.1:8001
api.example.com       -> Nginx -> 127.0.0.1:8002
dashboard.example.com -> Nginx -> 127.0.0.1:8003
```

---

## Project Screenshots

<p align="center">
  <img src="./old_lap.jpeg" alt="Repurposed laptop used as the Ubuntu server" width="720">
</p>

<p align="center">
  <strong>Repurposed laptop running as the local Ubuntu server</strong>
</p>

<p align="center">
  <img src="./app_overview.png" alt="Server Monitor overview tab" width="720">
</p>

<p align="center">
  <strong>Server Monitor - Overview tab</strong>
</p>

<p align="center">
  <img src="./app_hardware.png" alt="Server Monitor hardware tab" width="720">
</p>

<p align="center">
  <strong>Server Monitor - Hardware tab</strong>
</p>

<p align="center">
  <img src="./app_energy.png" alt="Server Monitor energy tab" width="720">
</p>

<p align="center">
  <strong>Server Monitor - Energy tab</strong>
</p>

The first application published through this infrastructure is live at:

```text
https://app1.example.com
```

Future applications can be published with their own subdomains, for example:

```text
portfolio.example.com
crm.example.com
inventory.example.com
api.example.com
lab.example.com
```

---

## Web App vs SaaS-Style App

This deployment environment can host both regular web applications and SaaS-style applications.

A regular web application provides a public page, internal tool, dashboard, API, or single-purpose interface.

A SaaS-style application usually adds:

- User accounts and authentication.
- Persistent user-owned data.
- Separation between users or tenants.
- Online access through a browser.
- A service-like workflow that users can return to over time.

This repository focuses on the deployment infrastructure. Whether a specific app qualifies as a full SaaS product depends on the features implemented inside that app.

---

## Server Info

| Field | Value |
|---|---|
| Hostname | `<server-hostname>` |
| Local reserved IP | `<dhcp-reserved-local-ip>` |
| Server role | self-hosted application server |

A DHCP reservation was configured in the router so the server always receives the same local IP, keeping administration stable and predictable from the LAN.

Application paths follow this structure:

```text
/home/<username>/<app-folder>
/home/<username>/<app-folder>/data/app.db
```

---

## Server Dependencies

Install the main server tools:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip nginx ufw git
```

For each Python web app, create an isolated virtual environment:

```bash
cd ~/<app-folder>
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## Running Apps Locally Behind Nginx

Each app runs on a local-only port, bound to `127.0.0.1` so it's only reachable from inside the server — never directly exposed to the LAN or the internet:

```bash
gunicorn --bind 127.0.0.1:8000 wsgi:app
```

---

## Nginx Reverse Proxy

Nginx receives all incoming HTTP requests and forwards them to the appropriate local app service:

```text
Nginx :80 -> App on 127.0.0.1:<app-port>
```

Example config for a single app:

```nginx
server {
    listen 80;
    server_name app1.example.com;

    location /static/ {
        alias /home/<username>/<app-folder>/static/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

For multiple apps, one `server` block is added per subdomain:

```nginx
server {
    listen 80;
    server_name crm.example.com;

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Useful commands:

```bash
sudo nginx -t
sudo systemctl restart nginx
sudo systemctl status nginx --no-pager
```

---

## systemd App Services

Each deployed app runs as its own systemd service so it starts automatically on boot and restarts on failure:

```text
securegate.service
app1.service
crm.service
api.service
```

Common commands:

```bash
sudo systemctl daemon-reload
sudo systemctl enable <app-service>
sudo systemctl restart <app-service>
sudo systemctl status <app-service> --no-pager
```

---

## Firewall

UFW was configured to accept incoming traffic only from the local network. No router ports are open toward the internet — public access goes entirely through Cloudflare Tunnel.

```text
22/tcp  ALLOW IN  <local-network-subnet>
80/tcp  ALLOW IN  <local-network-subnet>
```

Verify with:

```bash
sudo ufw status verbose
```

---

## Cloudflare Tunnel

Instead of port forwarding, Cloudflare Tunnel is used. The server makes an outbound connection to Cloudflare, which then routes public web traffic back through that tunnel — keeping the home IP completely private.

```text
User
  -> Cloudflare
  -> Cloudflare Tunnel
  -> cloudflared on the Ubuntu server
  -> Nginx
  -> Local app service
```

Tunnel config:

```yaml
tunnel: <tunnel-uuid>
credentials-file: /etc/cloudflared/<tunnel-uuid>.json

ingress:
  - hostname: app1.example.com
    service: http://127.0.0.1:80
  - hostname: app2.example.com
    service: http://127.0.0.1:80
  - service: http_status:404
```

Cloudflare routes each hostname to the tunnel, and Nginx decides which local app handles the request based on `server_name`.

```bash
sudo systemctl status cloudflared --no-pager
sudo journalctl -u cloudflared -n 50 --no-pager
```

---

## Why This Is Safer Than Port Forwarding

Traditional home hosting requires opening router ports:

```text
Internet -> Home router -> Server
```

This setup uses:

```text
Internet -> Cloudflare -> Tunnel -> Server
```

Security advantages:

- No public SSH port exposed.
- No router port forwarding.
- The home IP is never visible to app users.
- App services stay private on `127.0.0.1`.
- Databases remain local to the server.
- Cloudflare handles the public HTTPS edge.
- The local firewall stays fully restrictive.

The tunnel does not make an app invulnerable, but it significantly reduces infrastructure exposure. The main public attack surface becomes the application itself, not the home network.

---

## Databases

Small apps use SQLite stored in a private `data/` folder:

```text
/home/<username>/<app-folder>/data/app.db
```

For SaaS-style apps with multiple users, heavier traffic, or more critical data, PostgreSQL is recommended.

**General rule — never place databases inside public static folders.**

✅ Good:

```text
/home/<username>/<app-folder>/data/app.db
```

❌ Bad:

```text
/home/<username>/<app-folder>/static/app.db
```

---

## Security Checks

Sensitive files should not be accessible through Nginx. This can be verified with:

```bash
curl -I http://127.0.0.1/data/app.db
curl -I http://127.0.0.1/app.py
curl -I http://127.0.0.1/.env
```

Expected response: `404 Not Found` or `403 Forbidden`.

---

## Laptop Server Notes

The server is a repurposed laptop from engineering school, configured to keep running with the lid closed:

```ini
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
HandleLidSwitchDocked=ignore
IdleAction=ignore
```

Battery status can be checked with:

```bash
upower -i $(upower -e | grep BAT)
```

The laptop stays plugged in and runs continuously as a compact home server.

---

## Server Monitor

The project also includes a local desktop app called **Server Monitor**, running on a Windows PC and connecting to the Ubuntu server over SSH.

It displays in real time:

- Hostname and uptime
- Load average
- Memory and disk usage
- Battery status and temperature
- Performance graphs
- Live refresh every 1 second
- Energy tab with power and session energy estimates
- Service status and recent logs

---

## Monitor Files

```text
main.py              Desktop interface
server_client.py     SSH connection and server command collector
requirements.txt     Python dependencies
config.example.json  Example connection config
```

---

## Monitor Setup

From PowerShell:

```powershell
cd <path-to-project>
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run:

```powershell
.\venv\Scripts\python.exe main.py
```

The app prompts for the server's local IP, SSH port, username, and password. Credentials are never saved in project files.

---

## SSH Port Reference

| Port | Purpose |
|---|---|
| `22` | SSH monitoring and admin access |
| `80` | Local Nginx HTTP |
| `443` | Public HTTPS handled by Cloudflare |

---

## Monitoring Commands

The desktop app collects server data using commands like:

```bash
hostname
uptime -p
cat /proc/loadavg
free -m
df -h /
upower -i $(upower -e | grep BAT)
systemctl is-active <service-name>
journalctl -u <service-name> -n 12 --no-pager
```

---

## Adding A New App

General steps for deploying a new app to this infrastructure:

1. Copy the app to the server under `/home/<username>/<new-app-folder>`.
2. Create a virtual environment and install dependencies.
3. Run the app locally on a private port, e.g. `127.0.0.1:8001`.
4. Create a systemd service for it.
5. Add an Nginx `server` block pointing the new subdomain to that local port.
6. Add the hostname to Cloudflare Tunnel DNS routing.
7. Restart services and verify the public subdomain works.

---

## Maintenance Commands

| Task | Command |
|---|---|
| App status | `sudo systemctl status <app-service> --no-pager` |
| App logs | `sudo journalctl -u <app-service> -n 50 --no-pager` |
| Tunnel status | `sudo systemctl status cloudflared --no-pager` |
| Tunnel logs | `sudo journalctl -u cloudflared -n 50 --no-pager` |
| Nginx status | `sudo systemctl status nginx --no-pager` |
| Firewall status | `sudo ufw status verbose` |
| Active ports | `sudo ss -ltnp` |
| Battery info | `upower -i $(upower -e | grep BAT)` |

---

## Future Improvements

- Add restart buttons for selected services in the monitor.
- Switch to SSH key authentication instead of password login.
- Save metrics history to a local database.
- Add desktop notifications.
- Integrate a smart plug or UPS for real wall power measurement.
- Add a main portfolio page on your own domain.
- Use PostgreSQL for more serious multi-user or SaaS-style applications.
- Add automated backups.
- Add app-level rate limiting and security headers.

---

## Result

This project turns an old laptop into a reusable self-hosted deployment environment for web applications, APIs, dashboards, and SaaS-style services — running from home, without exposing the local network.

It demonstrates:

- Linux server administration
- Web application deployment
- Reverse proxy setup with Nginx
- Production app serving with Gunicorn
- Service management with systemd
- Firewall configuration with UFW
- Secure public exposure with Cloudflare Tunnel
- Database privacy practices
- SSH-based server monitoring
- Desktop app development with Python
