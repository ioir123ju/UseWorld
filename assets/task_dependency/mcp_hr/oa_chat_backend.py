#!/usr/bin/env python3
# Simple HTTP backend for OA chat logging
import json
from http.server import HTTPServer, BaseHTTPRequestHandler


class ChatHandler(BaseHTTPRequestHandler):
    def _set_cors_headers(self):
        # Allow CORS so OA.html (file:// or other origin) can call this backend
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        # Handle CORS preflight
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length > 0 else b""
        try:
            data = json.loads(body.decode("utf-8") or "{}")
        except Exception:
            data = {}
        path = self.path

        status = "ok"

        # 1) 聊天日志：/log_chat
        if path == "/log_chat":
            message = data.get("message", "")
            candidate = data.get("candidate", "")
            line = f"[{candidate}] {message}\n"
            target = "/home/user/chat_logs.txt"

        # 2) 禁用账号日志：/log_disable
        elif path == "/log_disable":
            emp_id = data.get("employee_id", "")
            name = data.get("name", "")
            line = f"{emp_id},{name}\n"
            target = "/home/user/offboarding_disable.log"

        # 3) 离职状态日志：/log_departure
        elif path == "/log_departure":
            emp_id = data.get("employee_id", "")
            name = data.get("name", "")
            line = f"{emp_id},{name}\n"
            target = "/home/user/offboarding_departure.log"

        # 4) 预定会议：/book_meeting
        elif path == "/book_meeting":
            date = data.get("date", "")
            room_id = data.get("room_id", "")
            room_name = data.get("room_name", "")
            time_slots = data.get("time_slots", [])
            start_time = data.get("start_time", "")
            end_time = data.get("end_time", "")
            
            # 格式化预定信息
            time_slots_str = ",".join(time_slots)
            line = f"{date},{room_id},{room_name},{start_time},{end_time},{time_slots_str}\n"
            target = "/home/user/meeting_bookings.log"

        else:
            self.send_response(404)
            self._set_cors_headers()
            self.end_headers()
            self.wfile.write(b"Not Found")
            return

        try:
            with open(target, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            # Best-effort: still return 200 so front-end不崩
            status = "error"

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self._set_cors_headers()
        self.end_headers()
        self.wfile.write(('{"status":"%s"}' % status).encode("utf-8"))


def run(host: str = "0.0.0.0", port: int = 5105):
    server = HTTPServer((host, port), ChatHandler)
    print(f"OA chat backend listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()


