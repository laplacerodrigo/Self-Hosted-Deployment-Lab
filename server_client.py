import paramiko


class ServerClient:
    def __init__(self, host, port, username, password):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.client = None

    def connect(self):
        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.client.connect(
            hostname=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            timeout=8,
            banner_timeout=8,
            auth_timeout=8,
        )

    def close(self):
        if self.client:
            self.client.close()
            self.client = None

    def run(self, command):
        if not self.client:
            raise RuntimeError("SSH client is not connected")

        stdin, stdout, stderr = self.client.exec_command(command, timeout=10)
        output = stdout.read().decode("utf-8", errors="replace").strip()
        error = stderr.read().decode("utf-8", errors="replace").strip()

        if error and not output:
            return error

        return output

    def collect_status(self):
        return {
            "hostname": self.run("hostname"),
            "uptime": self.run("uptime -p"),
            "load": self.run("cat /proc/loadavg | awk '{print $1, $2, $3}'"),
            "load_1": self.run("awk '{print $1}' /proc/loadavg"),
            "memory": self.run("free -m | awk '/Mem:/ {print $3 \" MB / \" $2 \" MB\"}'"),
            "memory_percent": self.run("free | awk '/Mem:/ {printf \"%.1f\", $3/$2*100}'"),
            "disk": self.run("df -h / | awk 'NR==2 {print $3 \" / \" $2 \" (\" $5 \")\"}'"),
            "disk_percent": self.run("df / | awk 'NR==2 {gsub(\"%\", \"\", $5); print $5}'"),
            "battery": self.run("upower -i $(upower -e | grep BAT) | awk '/percentage|capacity|state/ {print $1, $2}'"),
            "battery_percent": self.run("upower -i $(upower -e | grep BAT | head -n 1) | awk '/percentage:/ {gsub(\"%\", \"\", $2); print $2}'"),
            "battery_state": self.run("upower -i $(upower -e | grep BAT | head -n 1) | awk '/state:/ {print $2}'"),
            "power_watts": self.run("upower -i $(upower -e | grep BAT | head -n 1) | awk '/energy-rate:/ {print $2}'"),
            "ac_online": self.run("cat /sys/class/power_supply/A*/online 2>/dev/null | head -n 1"),
            "temperature": self.run("cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -nr | head -n 1 | awk '{printf \"%.1f\", $1/1000}'"),
            "securegate": self.run("systemctl is-active securegate"),
            "cloudflared": self.run("systemctl is-active cloudflared"),
            "nginx": self.run("systemctl is-active nginx"),
            "securegate_logs": self.run("journalctl -u securegate -n 12 --no-pager"),
            "cloudflared_logs": self.run("journalctl -u cloudflared -n 8 --no-pager"),
        }
