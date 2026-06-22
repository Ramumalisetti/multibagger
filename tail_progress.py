import time
import os
import re
import json

log_file = r"C:\Users\ramum\.gemini\antigravity\brain\a0dbc284-3886-4ca2-9720-e6f48ab48508\.system_generated\tasks\task-152.log"
out_file = r"c:\Work\Multibagger\progress.json"

pattern = re.compile(r"\]\s+(\d+)%\s+\|\s+(\d+)/(\d+)\s+\|\s+Passed:\s+(\d+)\s+\|\s+Current:\s+(\S+)")

while True:
    try:
        if os.path.exists(log_file):
            with open(log_file, "r") as f:
                lines = f.readlines()
            
            # Search from bottom
            for line in reversed(lines):
                match = pattern.search(line)
                if match:
                    pct = int(match.group(1))
                    scanned = int(match.group(2))
                    total = int(match.group(3))
                    passed = int(match.group(4))
                    current = match.group(5)
                    
                    data = {
                        "percent": pct,
                        "scanned": scanned,
                        "total": total,
                        "passed": passed,
                        "current_symbol": current
                    }
                    with open(out_file, "w") as jf:
                        json.dump(data, jf)
                    break
    except Exception as e:
        print(e)
    
    time.sleep(2)
