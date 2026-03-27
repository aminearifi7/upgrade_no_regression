import paramiko
import traceback

print("Testing SSH to 192.168.3.5...")
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
try:
    client.connect(hostname='192.168.1.1', port=22, username='root', password='sah', timeout=10, look_for_keys=False, allow_agent=False)
    print("Connected to 192.168.1.1!")
    stdin, stdout, stderr = client.exec_command('ls')
    print("Output:", stdout.read().decode())
    client.close()
except Exception as e:
    print("Failed!")
    traceback.print_exc()
