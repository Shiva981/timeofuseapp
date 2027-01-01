import threading
from datetime import datetime
from typing import Any, Dict, Tuple

from .database import (
    DEFAULT_DB_PATH,
    get_sim_state_row,
    now_local,
    parse_local_iso,
    save_sim_state_row,
)


def get_sim_tariff(hour: int, minute: int) -> Tuple[str, float]:
    total_min = hour * 60 + minute
    if total_min < 360 or total_min >= 1320:  # 00:00 - 05:59, 22:00 - 23:59
        return "offpeak", 4.0
    elif 1080 <= total_min < 1320:           # 18:00 - 21:59
        return "peak", 9.0
    else:                                     # 06:00 - 17:59
        return "normal", 6.0


def _advance_state_dict(state: Dict[str, Any], live_real_power: float, now: datetime) -> bool:
    """
    Advances simulation accumulators based on elapsed time since last_step_time.
    Returns True if the state row changed and should be saved.
    """
    if not state.get("enabled"):
        return False

    last_dt = parse_local_iso(state.get("last_step_time"))
    if last_dt is None:
        state["last_step_time"] = now.isoformat()
        return True

    dt = (now - last_dt).total_seconds()
    if dt <= 0.0:
        return False
    # Guard against huge jumps after long tab/server inactivity
    if dt > 30.0:
        dt = 2.0

    state["last_step_time"] = now.isoformat()

    use_live = bool(state.get("use_live_power", True))
    load = float(live_real_power if use_live else state.get("manual_load_watts", 0.0))
    if load < 0.0:
        load = 0.0

    # Energy increment in kWh = (W * s) / 3,600,000
    delta_e = (load * dt) / 3600000.0
    period, _rate = get_sim_tariff(int(state["sim_hour"]), int(state["sim_minute"]))

    e_off = float(state.get("energy_offpeak", 0.0))
    e_nor = float(state.get("energy_normal", 0.0))
    e_pk = float(state.get("energy_peak", 0.0))

    if period == "offpeak":
        e_off += delta_e
    elif period == "peak":
        e_pk += delta_e
    else:
        e_nor += delta_e

    e_tot = e_off + e_nor + e_pk
    cost_tot = (e_off * 4.0) + (e_nor * 6.0) + (e_pk * 9.0)

    state["energy_offpeak"] = e_off
    state["energy_normal"] = e_nor
    state["energy_peak"] = e_pk
    state["energy_total"] = e_tot
    state["cost_total"] = cost_tot
    return True


def _format_state_response(state: Dict[str, Any], current_live_power: float = 0.0) -> Dict[str, Any]:
    hour = int(state.get("sim_hour", 23))
    minute = int(state.get("sim_minute", 0))
    second = int(state.get("sim_second", 0))
    use_live = bool(state.get("use_live_power", True))
    period, rate = get_sim_tariff(hour, minute)
    active_power = float(current_live_power if use_live else state.get("manual_load_watts", 0.0))
    time_str = f"{hour:02d}:{minute:02d}:{second:02d}"

    return {
        "enabled": bool(state.get("enabled", False)),
        "sim_time": time_str,
        "sim_hour": hour,
        "sim_minute": minute,
        "tariff_period": period,
        "tariff_rate": rate,
        "use_live_power": use_live,
        "load_power": round(active_power, 1),
        "energy_total": round(float(state.get("energy_total", 0.0)), 4),
        "energy_offpeak": round(float(state.get("energy_offpeak", 0.0)), 4),
        "energy_normal": round(float(state.get("energy_normal", 0.0)), 4),
        "energy_peak": round(float(state.get("energy_peak", 0.0)), 4),
        "cost_total": round(float(state.get("cost_total", 0.0)), 2),
    }


class SimulationService:
    """
    Isolated Time-of-Use simulation service.
    Supports both:
    - In-memory stepping (for unit tests)
    - Database-persisted on-demand stepping (for Vercel serverless functions)
    """

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self.lock = threading.Lock()
        self.enabled = False

        # Simulated Clock
        self.sim_hour = 23
        self.sim_minute = 0
        self.sim_second = 0
        self.time_source = "manual_fixed"

        # Load power input
        self.manual_load_watts: float = 100.0
        self.use_live_power: bool = True

        # Simulation Accumulators (kWh)
        self.energy_offpeak: float = 0.0
        self.energy_normal: float = 0.0
        self.energy_peak: float = 0.0
        self.energy_total: float = 0.0

        # Cost (INR)
        self.cost_total: float = 0.0
        self.last_step_time = now_local()

    # ---------------- In-memory helpers (legacy / unit tests) ----------------
    def set_time(self, hour: int, minute: int, second: int = 0):
        with self.lock:
            self.sim_hour = max(0, min(23, int(hour)))
            self.sim_minute = max(0, min(59, int(minute)))
            self.sim_second = max(0, min(59, int(second)))

    def set_controls(self, enabled: bool, use_live_power: bool = True, manual_watts: float = 100.0):
        with self.lock:
            self.enabled = bool(enabled)
            self.use_live_power = bool(use_live_power)
            self.manual_load_watts = max(0.0, float(manual_watts))
            self.last_step_time = now_local()

    def reset(self):
        with self.lock:
            self.energy_offpeak = 0.0
            self.energy_normal = 0.0
            self.energy_peak = 0.0
            self.energy_total = 0.0
            self.cost_total = 0.0
            self.last_step_time = now_local()

    def step(self, live_real_power: float = 0.0):
        with self.lock:
            state = {
                "enabled": self.enabled,
                "sim_hour": self.sim_hour,
                "sim_minute": self.sim_minute,
                "sim_second": self.sim_second,
                "use_live_power": self.use_live_power,
                "manual_load_watts": self.manual_load_watts,
                "energy_offpeak": self.energy_offpeak,
                "energy_normal": self.energy_normal,
                "energy_peak": self.energy_peak,
                "energy_total": self.energy_total,
                "cost_total": self.cost_total,
                "last_step_time": self.last_step_time.isoformat(),
            }
            if _advance_state_dict(state, live_real_power, now_local()):
                self.energy_offpeak = state["energy_offpeak"]
                self.energy_normal = state["energy_normal"]
                self.energy_peak = state["energy_peak"]
                self.energy_total = state["energy_total"]
                self.cost_total = state["cost_total"]
                parsed = parse_local_iso(state["last_step_time"])
                if parsed is not None:
                    self.last_step_time = parsed

    def get_state(self, current_live_power: float = 0.0) -> Dict[str, Any]:
        with self.lock:
            return _format_state_response(
                {
                    "enabled": self.enabled,
                    "sim_hour": self.sim_hour,
                    "sim_minute": self.sim_minute,
                    "sim_second": self.sim_second,
                    "use_live_power": self.use_live_power,
                    "manual_load_watts": self.manual_load_watts,
                    "energy_offpeak": self.energy_offpeak,
                    "energy_normal": self.energy_normal,
                    "energy_peak": self.energy_peak,
                    "energy_total": self.energy_total,
                    "cost_total": self.cost_total,
                },
                current_live_power=current_live_power,
            )

    # ---------------- DB-persisted helpers (Vercel serverless) ----------------
    def sync_and_get_state(self, current_live_power: float = 0.0) -> Dict[str, Any]:
        with self.lock:
            now = now_local()
            state = get_sim_state_row(db_path=self.db_path)
            if _advance_state_dict(state, current_live_power, now):
                save_sim_state_row(state, db_path=self.db_path)
            return _format_state_response(state, current_live_power=current_live_power)

    def update_controls_persisted(
        self,
        enabled: bool,
        use_live_power: bool = True,
        manual_watts: float = 100.0,
        current_live_power: float = 0.0,
    ) -> Dict[str, Any]:
        with self.lock:
            now = now_local()
            state = get_sim_state_row(db_path=self.db_path)
            # Finalize any elapsed interval under previous settings first
            _advance_state_dict(state, current_live_power, now)
            state["enabled"] = 1 if enabled else 0
            state["use_live_power"] = 1 if use_live_power else 0
            state["manual_load_watts"] = max(0.0, float(manual_watts))
            state["last_step_time"] = now.isoformat()
            save_sim_state_row(state, db_path=self.db_path)
            return _format_state_response(state, current_live_power=current_live_power)

    def update_time_persisted(
        self,
        hour: int,
        minute: int,
        second: int = 0,
        current_live_power: float = 0.0,
    ) -> Dict[str, Any]:
        with self.lock:
            now = now_local()
            state = get_sim_state_row(db_path=self.db_path)
            _advance_state_dict(state, current_live_power, now)
            state["sim_hour"] = max(0, min(23, int(hour)))
            state["sim_minute"] = max(0, min(59, int(minute)))
            state["sim_second"] = max(0, min(59, int(second)))
            state["last_step_time"] = now.isoformat()
            save_sim_state_row(state, db_path=self.db_path)
            return _format_state_response(state, current_live_power=current_live_power)

    def reset_persisted(self, current_live_power: float = 0.0) -> Dict[str, Any]:
        with self.lock:
            now = now_local()
            state = get_sim_state_row(db_path=self.db_path)
            state["energy_offpeak"] = 0.0
            state["energy_normal"] = 0.0
            state["energy_peak"] = 0.0
            state["energy_total"] = 0.0
            state["cost_total"] = 0.0
            state["last_step_time"] = now.isoformat()
            save_sim_state_row(state, db_path=self.db_path)
            return _format_state_response(state, current_live_power=current_live_power)
