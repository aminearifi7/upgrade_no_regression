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
        if not self.connect():
            raise Exception(f"Failed to connect to SSH at {self.host}")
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
                timeout=30,
                look_for_keys=False,
                allow_agent=False,
                disabled_algorithms={'pubkeys': ['rsa-sha2-256', 'rsa-sha2-512']}
            )
            self.logger.info("SSH connection established.")
            return True
        except Exception as e:
            self.logger.error(f"SSH connection failed: {e}")
            return False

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

    def set_vap_ssid(self, vap, ssid):
        """Sets the SSID for a specific VAP via ubus-cli as a fallback."""
        self.logger.info(f"Setting SSID '{ssid}' for VAP '{vap}' via ubus-cli DM...")
        cmd = f"ubus-cli 'Device.WiFi.SSID.{vap}.SSID={ssid}'"
        try:
            self.execute_command(cmd)
            return True
        except Exception:
            return False

    def set_vap_password(self, vap, password):
        """Sets the password for a specific VAP via ubus-cli as a fallback."""
        self.logger.info(f"Setting Password '{password}' for VAP '{vap}' via ubus-cli DM...")
        cmd = f"ubus-cli 'Device.WiFi.AccessPoint.{vap}.Security.KeyPassphrase={password}'"
        try:
            self.execute_command(cmd)
            return True
        except Exception:
            return False

    def set_vap_security_mode(self, vap, mode="WPA3-Personal"):
        """Sets the security mode for a specific VAP via ubus-cli as a fallback."""
        self.logger.info(f"Setting Security Mode '{mode}' for VAP '{vap}' via ubus-cli DM...")
        cmd = f"ubus-cli 'Device.WiFi.AccessPoint.{vap}.Security.ModeEnabled={mode}'"
        try:
            self.execute_command(cmd)
            return True
        except Exception:
            return False

    def set_admin_password(self, password):
        """Sets the admin password via ubus-cli as a fallback."""
        self.logger.info(f"Setting admin password via ubus-cli DM...")
        cmd = f"ubus-cli 'Device.Users.User.1.Password={password}'"
        try:
            self.execute_command(cmd)
            return True
        except Exception:
            return False

    def configure_acs(self):
        """Configures all ACS settings via ubus-cli as requested."""
        self.logger.info("Configuring ACS/CWMP parameters via ubus-cli...")
        
        commands = [
            "ManagementServer.?&",
            "ManagementServer.URL=http://10.255.25.4/ACS",
            "ManagementServer.Username=admin",
            "ManagementServer.Password=cpetest",
            "ManagementServer.ConnectionRequestUsername=softathome",
            "ManagementServer.ConnectionRequestPassword=softathome",
            "ManagementServer.PeriodicInformInterval=120",
            "ManagementServer.AllowConnectionRequestFromAddress=",
            "ManagementServer.EnableCWMP=1"
        ]
        
        success = True
        for cmd_body in commands:
            cmd = f"ubus-cli '{cmd_body}'"
            try:
                self.execute_command(cmd)
            except Exception as e:
                self.logger.error(f"Failed to execute ACS command '{cmd}': {e}")
                success = False
        
        return success