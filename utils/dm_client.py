import paramiko
import time
from utils.logger import Logger
from utils.config import Config

class DMClient:
    """SSH Client to interact with the Home Gateway via CLI (Data Model / ubus)."""
    
    def __init__(self, host="192.168.1.1", port=22, username="root", password="sah"):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.client = None
        self.logger = Logger().get_logger()

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()

    def connect(self):
        """Establishes SSH connection."""
        try:
            self.logger.info(f"Connecting to SSH {self.username}@{self.host}...")
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.client.connect(
                hostname=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                timeout=10
            )
            self.logger.info("SSH connection established.")
        except Exception as e:
            self.logger.error(f"SSH connection failed: {e}")
            raise

    def disconnect(self):
        """Closes SSH connection."""
        if self.client:
            self.client.close()
            self.logger.info("SSH connection closed.")

    def execute_command(self, command):
        """Executes a command and raises an exception if it fails."""
        if not self.client:
            raise Exception("Not connected to SSH.")
        
        self.logger.info(f"Executing SSH command: {command}")
        stdin, stdout, stderr = self.client.exec_command(command)
        output = stdout.read().decode().strip()
        error = stderr.read().decode().strip()
        
        if error and ("failed" in error.lower() or "not found" in error.lower() or "error" in error.lower()):
            self.logger.error(f"SSH command failed: {error}")
            raise Exception(f"SSH command failed: {error}")
        
        if error:
            self.logger.warning(f"SSH command stderr (non-fatal): {error}")
            
        return output

    def set_wifi_ssids(self, ssid24="242424", ssid5="5555", ssid6="666"):
        """Sets SSIDs for all bands via ubus-cli as a split-vaps fallback."""
        self.logger.info(f"Splitting WiFi SSIDs via ubus-cli DM (2.4G={ssid24}, 5G={ssid5}, 6G={ssid6})...")
        cmds = [
            f"ubus-cli 'Device.WiFi.SSID.vap2g0priv.SSID={ssid24}'",
            f"ubus-cli 'Device.WiFi.SSID.vap5g0priv.SSID={ssid5}'",
            f"ubus-cli 'Device.WiFi.SSID.vap6g0priv.SSID={ssid6}'"
        ]
        try:
            for cmd in cmds:
                self.execute_command(cmd)
            return True
        except Exception as e:
            self.logger.error(f"Failed to set SSIDs via ubus-cli: {e}")
            return False