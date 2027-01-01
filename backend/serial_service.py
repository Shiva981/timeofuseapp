import serial
import serial.tools.list_ports
import threading
import json
import time
import uuid
from datetime import datetime
from typing import Optional, Dict, Any

from .database import insert_real_reading

class SerialService:
    def __init__(self, port: Optional[str] = None, baudrate: int = 115200):
        self.port = port
        self.baudrate = baudrate
        self.ser: Optional[serial.Serial] = None
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.lock = threading.Lock()
        
        # State tracking
        self.connected = False
        self.last_seen: Optional[datetime] = None
        self.latest_telemetry: Optional[Dict[str, Any]] = None
        self.reported_relay_state: int = 0
        
        # Pending command ACK wait
        self._pending_command_id: Optional[str] = None
        self._pending_command_result: Optional[Dict[str, Any]] = None
        self._command_event = threading.Event()
        
    def find_esp32_port(self) -> Optional[str]:
        if self.port:
            return self.port
        ports = list(serial.tools.list_ports.comports())
        for p in ports:
            # Look for common USB-UART descriptors (CP210x, CH340, FTDI, USB Serial)
            desc = (p.description or "").lower()
            mfg = (p.manufacturer or "").lower()
            if any(k in desc or k in mfg for k in ["cp210", "ch340", "ftdi", "usb-serial", "uart"]):
                return p.device
        if ports:
            # Fallback to first non-bluetooth port if available
            for p in ports:
                if "bluetooth" not in (p.description or "").lower():
                    return p.device
        return None

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except Exception:
                pass
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)

    def _run_loop(self):
        while self.running:
            target_port = self.find_esp32_port()
            if not target_port:
                with self.lock:
                    self.connected = False
                time.sleep(2.0)
                continue

            try:
                self.ser = serial.Serial(target_port, self.baudrate, timeout=1.0)
                with self.lock:
                    self.connected = True
                    self.port = target_port

                # Sync RTC with PC host time upon connection
                time.sleep(1.5)
                self.sync_time()

                buffer = ""
                while self.running and self.ser.is_open:
                    line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                    if not line:
                        continue
                    
                    if line.startswith("{") and line.endswith("}"):
                        try:
                            msg = json.loads(line)
                            self._handle_message(msg)
                        except json.JSONDecodeError:
                            pass
                            
            except (serial.SerialException, OSError):
                with self.lock:
                    self.connected = False
                if self.ser:
                    try:
                        self.ser.close()
                    except Exception:
                        pass
                time.sleep(2.0)

    def _handle_message(self, msg: Dict[str, Any]):
        msg_type = msg.get("type")
        
        if msg_type == "real":
            now = datetime.now()
            with self.lock:
                self.connected = True
                self.last_seen = now
                self.latest_telemetry = msg
                self.reported_relay_state = int(msg.get("relay", 0))
            # Persist to database (subject to 3s interval rule inside insert_real_reading)
            insert_real_reading(msg)
            
        elif msg_type == "ack":
            cmd_id = msg.get("id")
            if self._pending_command_id and cmd_id == self._pending_command_id:
                self._pending_command_result = msg
                self._command_event.set()
                with self.lock:
                    if "relay" in msg:
                        self.reported_relay_state = int(msg["relay"])
                        if self.latest_telemetry:
                            self.latest_telemetry["relay"] = self.reported_relay_state

        elif msg_type == "relay_change":
            with self.lock:
                self.reported_relay_state = int(msg.get("relay", 0))
                if self.latest_telemetry:
                    self.latest_telemetry["relay"] = self.reported_relay_state

    def send_relay_command(self, state: int, timeout: float = 3.0) -> Dict[str, Any]:
        with self.lock:
            if not self.connected or not self.ser or not self.ser.is_open:
                return {
                    "success": False,
                    "error": "ESP32 disconnected",
                    "reported_relay": self.reported_relay_state
                }

        req_id = f"cmd_{uuid.uuid4().hex[:6]}"
        cmd = {
            "cmd": "relay",
            "state": 1 if state else 0,
            "id": req_id
        }

        self._pending_command_id = req_id
        self._pending_command_result = None
        self._command_event.clear()

        try:
            cmd_str = json.dumps(cmd) + "\n"
            self.ser.write(cmd_str.encode("utf-8"))
        except Exception as e:
            return {
                "success": False,
                "error": f"Serial write failure: {str(e)}",
                "reported_relay": self.reported_relay_state
            }

        # Wait for ESP32 acknowledgement
        ack_received = self._command_event.wait(timeout=timeout)
        self._pending_command_id = None

        if not ack_received:
            return {
                "success": False,
                "error": "Command timed out waiting for ESP32 acknowledgement",
                "reported_relay": self.reported_relay_state
            }

        res = self._pending_command_result or {}
        if res.get("status") == "ok":
            return {
                "success": True,
                "reported_relay": int(res.get("relay", state))
            }
        else:
            return {
                "success": False,
                "error": res.get("msg", "Unknown error from firmware"),
                "reported_relay": self.reported_relay_state
            }

    def sync_time(self) -> bool:
        with self.lock:
            if not self.ser or not self.ser.is_open:
                return False
        now = datetime.now()
        cmd = {
            "cmd": "synctime",
            "id": f"sync_{uuid.uuid4().hex[:6]}",
            "y": now.year,
            "m": now.month,
            "d": now.day,
            "h": now.hour,
            "min": now.minute,
            "s": now.second
        }
        try:
            cmd_str = json.dumps(cmd) + "\n"
            self.ser.write(cmd_str.encode("utf-8"))
            return True
        except Exception:
            return False

    def get_status(self) -> Dict[str, Any]:
        with self.lock:
            now = datetime.now()
            is_stale = True
            if self.last_seen:
                is_stale = (now - self.last_seen).total_seconds() > 6.0
                
            return {
                "connected": self.connected and not is_stale,
                "port": self.port,
                "last_seen": self.last_seen.isoformat() if self.last_seen else None,
                "is_stale": is_stale,
                "relay_state": self.reported_relay_state,
                "latest_telemetry": self.latest_telemetry if (self.connected and not is_stale) else None
            }
