import paramiko
import traceback

print("Testing SSH with disabled algorithms to 192.168.3.5...")
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
try:
    client.connect(
        hostname='192.168.3.5', port=22, username='root', password='sah',
        timeout=10, look_for_keys=False, allow_agent=False,
        disabled_algorithms={'pubkeys': ['rsa-sha2-256', 'rsa-sha2-512']}
    )
    print("Connected Successfully!")
    client.close()
except Exception as e:
    print("Failed!")
    traceback.print_exc()
