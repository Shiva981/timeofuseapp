import pytest
import sys
import os
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.serial_service import SerialService

def test_valid_telemetry_message_handling():
    service = SerialService()
    valid_json = {
        "ver": 1,
        "type": "real",
        "ts": "2026-10-31T20:30:00",
        "v": 231.2,
        "i": 0.45,
        "p": 104.0,
        "e_tot": 0.0500,
        "e_off": 0.0000,
        "e_nor": 0.0000,
        "e_pk": 0.0500,
        "tariff": "peak",
        "rate": 9.0,
        "bill": 0.45,
        "relay": 1,
        "rtc_ok": True,
        "valid": True
    }
    
    service._handle_message(valid_json)
    status = service.get_status()
    assert status["relay_state"] == 1
    assert status["latest_telemetry"]["p"] == 104.0
    assert status["latest_telemetry"]["tariff"] == "peak"

def test_ack_message_handling():
    service = SerialService()
    service._pending_command_id = "req_test_123"
    
    ack_json = {
        "type": "ack",
        "cmd": "relay",
        "id": "req_test_123",
        "status": "ok",
        "relay": 0
    }
    
    service._handle_message(ack_json)
    assert service.reported_relay_state == 0
    assert service._pending_command_result["status"] == "ok"

def test_relay_change_event_handling():
    service = SerialService()
    event_json = {
        "type": "relay_change",
        "source": "blynk",
        "relay": 1
    }
    service._handle_message(event_json)
    assert service.reported_relay_state == 1

def test_malformed_and_ignored_messages():
    service = SerialService()
    # Message with wrong type or error type
    err_json = {
        "type": "error",
        "msg": "json_parse_error"
    }
    # Should not crash
    service._handle_message(err_json)
    assert service.reported_relay_state == 0

def test_unmatched_ack_handling():
    service = SerialService()
    service._pending_command_id = "expected_id"
    # Unmatched ACK with different ID
    unmatched_ack = {
        "type": "ack",
        "cmd": "relay",
        "id": "different_id",
        "status": "ok",
        "relay": 1
    }
    service._handle_message(unmatched_ack)
    # Pending command result should remain None
    assert service._pending_command_result is None
