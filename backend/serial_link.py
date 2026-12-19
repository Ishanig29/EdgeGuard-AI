"""ESP32 link. Protocol (UART, 115200 8N1): host sends 'ALERT,<class>,<severity>\\n'; ESP32 replies 'ACK\\n'.

Modes (env EDGEGUARD_MODE):
  sim     (default) - SimulatedLink; no hardware needed.
  serial  - SerialLink via pyserial on EDGEGUARD_SERIAL_PORT (e.g. /dev/ttyUSB0 or COM3).
If serial cannot open, the API falls back to SimulatedLink and reports the error.
"""
import os


class SimulatedLink:
    mode = "simulated"

    def __init__(self, error: str | None = None):
        self.sent: list[str] = []
        self.error = error

    def send_alert(self, cls: str, severity: str) -> str:
        msg = f"ALERT,{cls},{severity}\n"
        self.sent.append(msg)
        return msg.strip()

    def status(self) -> dict:
        s = {"mode": self.mode, "connected": False,
             "note": "simulated; no ESP32 attached"}
        if self.error:
            s["error"] = self.error
        return s


class SerialLink:
    mode = "serial"

    def __init__(self, port: str, baud: int = 115200):
        import serial  # pyserial, optional dependency
        self.port = port
        self.ser = serial.Serial(port, baud, timeout=0.5)

    def send_alert(self, cls: str, severity: str) -> str:
        msg = f"ALERT,{cls},{severity}\n"
        self.ser.write(msg.encode())
        return msg.strip()

    def status(self) -> dict:
        return {"mode": self.mode, "connected": bool(self.ser.is_open), "port": self.port}


def make_link():
    if os.getenv("EDGEGUARD_MODE", "sim") == "serial":
        try:
            return SerialLink(os.environ["EDGEGUARD_SERIAL_PORT"])
        except Exception as exc:  # missing port, pyserial, or permission error
            return SimulatedLink(error=str(exc))
    return SimulatedLink()
