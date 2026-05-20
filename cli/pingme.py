import click
import json
import os
import uuid
import subprocess
import time
import requests
import qrcode
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import threading
import re
from pathlib import Path

CONFIG_DIR = os.path.expanduser('~/.pingme')
CONFIG_FILE = os.path.join(CONFIG_DIR, 'config.json')

def load_config():
    if not os.path.exists(CONFIG_FILE):
        click.echo("PingMe is not configured. Run 'pingme init' first.", err=True)
        exit(1)
    with open(CONFIG_FILE, 'r') as f:
        return json.load(f)

def save_config(api_key, relay_url):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, 'w') as f:
        json.dump({'apiKey': api_key, 'relayUrl': relay_url}, f, indent=2)

def send_notification(title, body="", data=None):
    config = load_config()
    api_key = config['apiKey']
    relay_url = config['relayUrl'].rstrip('/')
    
    url = f"{relay_url}/api/notify"
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    payload = {
        'title': title,
        'body': body,
        'data': data or {}
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        click.echo(f"Warning: Failed to send notification - {e}", err=True)
        return None

@click.group()
def cli():
    """PingMe: Cross-Network Terminal Activity Notifier."""
    pass

@cli.command()
@click.option('--relay', prompt='Enter your Relay Backend URL (e.g., https://your-relay.onrender.com)', help='The public URL of your PingMe cloud relay.')
def init(relay):
    """Initialize PingMe and generate a pairing QR code."""
    api_key = str(uuid.uuid4())
    save_config(api_key, relay)
    
    qr_data = json.dumps({
        'apiKey': api_key,
        'relayUrl': relay
    })
    
    qr = qrcode.QRCode()
    qr.add_data(qr_data)
    qr.make(fit=True)
    
    click.echo("\n--- Scan this QR Code with the PingMe Android App ---\n")
    qr.print_ascii()
    click.echo("\nConfiguration saved to ~/.pingme/config.json\n")

@cli.command(context_settings=dict(ignore_unknown_options=True))
@click.argument('command', nargs=-1, type=click.UNPROCESSED)
def run(command):
    """Wrap a command and notify upon completion."""
    if not command:
        click.echo("Please provide a command to run.", err=True)
        exit(1)
        
    cmd_str = ' '.join(command)
    click.echo(f"Running: {cmd_str}")
    
    start_time = time.time()
    
    process = subprocess.Popen(
        cmd_str,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
    
    output_lines = []
    
    # Stream output
    for line in iter(process.stdout.readline, ''):
        print(line, end='')
        output_lines.append(line.rstrip())
        if len(output_lines) > 50:
            output_lines.pop(0)
            
    process.wait()
    duration = int(time.time() - start_time)
    exit_code = process.returncode
    
    stdout_tail = '\n'.join(output_lines)
    
    title = f"Command finished: {command[0]}"
    body = f"Exit code {exit_code} • Duration {duration}s"
    
    send_notification(title, body, data={
        'exitCode': exit_code,
        'durationSeconds': duration,
        'stdoutTail': stdout_tail,
        'command': cmd_str
    })

class LogHandler(FileSystemEventHandler):
    def __init__(self, filename, pattern, heartbeat, timeout_event):
        self.filename = Path(filename).absolute()
        self.pattern = re.compile(pattern)
        self.file_pos = 0
        self.matched = False
        self.timeout_event = timeout_event
        
        # initial read
        if self.filename.exists():
            self.file_pos = self.filename.stat().st_size

    def on_modified(self, event):
        if Path(event.src_path).absolute() == self.filename:
            self.check_file()

    def check_file(self):
        if self.matched: return
        try:
            with open(self.filename, 'r') as f:
                f.seek(self.file_pos)
                new_data = f.read()
                self.file_pos = f.tell()
                
                for line in new_data.splitlines():
                    if self.pattern.search(line):
                        self.matched = True
                        title = f"Pattern matched in {self.filename.name}"
                        send_notification(title, f"Match: {line}", data={'matchedLine': line})
                        self.timeout_event.set()
                        return
        except Exception as e:
            pass

def parse_duration(s):
    if s.endswith('m'): return int(s[:-1]) * 60
    if s.endswith('h'): return int(s[:-1]) * 3600
    if s.endswith('s'): return int(s[:-1])
    return int(s)

@cli.command()
@click.option('--file', required=True, type=click.Path(exists=True), help='Log file to watch.')
@click.option('--pattern', required=True, help='Regex pattern to match.')
@click.option('--heartbeat', help='Send a heartbeat every X (e.g. 30m).')
@click.option('--timeout', help='Timeout after X (e.g. 4h).')
def watch(file, pattern, heartbeat, timeout):
    """Monitor a log file for a regex pattern."""
    timeout_event = threading.Event()
    handler = LogHandler(file, pattern, heartbeat, timeout_event)
    
    observer = Observer()
    observer.schedule(handler, path=os.path.dirname(os.path.abspath(file)), recursive=False)
    observer.start()
    
    click.echo(f"Watching {file} for pattern '{pattern}'...")
    
    # Heartbeat thread
    if heartbeat:
        hb_sec = parse_duration(heartbeat)
        def hb_worker():
            while not timeout_event.wait(hb_sec):
                send_notification(f"Heartbeat: Watching {os.path.basename(file)}", "Still running...", data={'exitCode': 0})
        threading.Thread(target=hb_worker, daemon=True).start()
    
    # Timeout logic
    if timeout:
        to_sec = parse_duration(timeout)
        if not timeout_event.wait(to_sec):
            send_notification(f"Timeout: {os.path.basename(file)}", f"Pattern not found after {timeout}", data={'exitCode': 1})
            observer.stop()
    else:
        try:
            while not handler.matched:
                time.sleep(1)
        except KeyboardInterrupt:
            observer.stop()
            
    observer.stop()
    observer.join()

@cli.command()
@click.argument('message')
@click.option('--tag', help='Tag for the notification.')
@click.option('--data', multiple=True, help='Custom data as key=value pairs.')
def send(message, tag, data):
    """Send a manual notification."""
    custom_data = {}
    if tag: custom_data['tag'] = tag
    for d in data:
        if '=' in d:
            k, v = d.split('=', 1)
            custom_data[k] = v
            
    send_notification(message, data=custom_data)
    click.echo("Notification sent.")

if __name__ == '__main__':
    cli()
