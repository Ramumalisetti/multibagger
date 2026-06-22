import http.server
import socketserver
import json
import os
import subprocess

PORT = 8000
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def do_GET(self):
        if self.path == '/api/progress':
            try:
                progress_path = os.path.join(DIRECTORY, "progress.json")
                if os.path.exists(progress_path):
                    with open(progress_path, "r") as pf:
                        data = pf.read()
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data.encode('utf-8'))
                else:
                    self.send_response(404)
                    self.end_headers()
            except Exception as e:
                self.send_response(500)
                self.end_headers()
            return
        
        # Fallback to default static file handling
        super().do_GET()

    def do_POST(self):
        if self.path == '/api/token':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            try:
                data = json.loads(post_data)
                token = data.get('enctoken')
                universe = data.get('universe', 'index')
                if token:
                    config_path = os.path.join(DIRECTORY, "kite_config.json")
                    with open(config_path, "w") as f:
                        json.dump({"enctoken": token, "universe": universe, "note": "Config updated from dashboard."}, f, indent=2)
                    
                    response_data = json.dumps({"status": "success", "message": "Token updated successfully"}).encode('utf-8')
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Content-Length', str(len(response_data)))
                    self.end_headers()
                    self.wfile.write(response_data)
                else:
                    self.send_response(400)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "error", "message": "No token provided"}).encode())
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode())
        
        elif self.path == '/api/progress':
            try:
                progress_path = os.path.join(DIRECTORY, "progress.json")
                if os.path.exists(progress_path):
                    with open(progress_path, "r") as pf:
                        data = pf.read()
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data.encode('utf-8'))
                else:
                    self.send_response(404)
                    self.end_headers()
            except Exception as e:
                self.send_response(500)
                self.end_headers()
        
        elif self.path == '/api/scan':
            try:
                # Start the scanner script in the background
                scanner_path = os.path.join(DIRECTORY, "pre_breakout_scanner.py")
                # Using Popen to run asynchronously without blocking the server
                subprocess.Popen(["python", scanner_path], cwd=DIRECTORY)
                
                response_data = json.dumps({"status": "success", "message": "Scanner started"}).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.send_header('Content-Length', str(len(response_data)))
                self.end_headers()
                self.wfile.write(response_data)
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode())
        else:
            self.send_response(404)
            self.end_headers()

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print("Serving at port", PORT)
    httpd.serve_forever()
