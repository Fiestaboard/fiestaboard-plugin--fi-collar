"""Tests for the fi_collar plugin."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch, Mock

import pytest

from plugins.fi_collar import FiCollarPlugin, _fmt_duration, _extract_rest
from src.plugins.base import PluginResult

MANIFEST = json.loads("""
{
    "id": "fi_collar",
    "name": "Fi Collar",
    "version": "0.1.0",
    "settings_schema": {
        "type": "object",
        "properties": {
            "enabled": {"type": "boolean", "default": false},
            "email": {"type": "string"},
            "password": {"type": "string"},
            "pet_name": {"type": "string"},
            "refresh_seconds": {"type": "integer", "default": 600, "minimum": 300}
        },
        "required": ["email", "password"]
    }
}
""")

PETS_RESPONSE = {
    "data": {
        "currentUser": {
            "userHouseholds": [
                {
                    "household": {
                        "pets": [
                            {"id": "pet-123", "name": "Daisy"},
                            {"id": "pet-456", "name": "Rex"},
                        ]
                    }
                }
            ]
        }
    }
}

STATS_RESPONSE = {
    "data": {
        "pet": {
            "dailyStat": {
                "totalSteps": 8421,
                "stepGoal": 10000,
                "totalDistance": 4231.7,
            },
            "dailyRest": {
                "restSummaries": [
                    {
                        "start": "2026-05-31T00:00:00Z",
                        "end": "2026-05-31T23:59:59Z",
                        "data": {
                            "__typename": "ConcreteRestSummaryData",
                            "sleepAmounts": [
                                {"type": "SLEEP", "duration": 29520},
                                {"type": "NAP", "duration": 6300},
                            ],
                        },
                    }
                ]
            },
        }
    }
}


def _make_response(payload):
    r = Mock()
    r.json.return_value = payload
    r.raise_for_status = Mock()
    return r


@pytest.fixture
def plugin():
    return FiCollarPlugin(MANIFEST)


@pytest.fixture
def configured_plugin():
    p = FiCollarPlugin(MANIFEST)
    p.config = {
        "email": "user@example.com",
        "password": "hunter2",
    }
    return p


class TestFiCollarPlugin:

    def test_plugin_id(self, plugin):
        assert plugin.plugin_id == "fi_collar"

    def test_manifest_valid(self):
        manifest_path = Path(__file__).parent.parent / "manifest.json"
        with open(manifest_path) as f:
            m = json.load(f)
        for field in ("id", "name", "version"):
            assert field in m

    def test_validate_config_missing_credentials(self, plugin):
        errors = plugin.validate_config({})
        assert any("email" in e for e in errors)
        assert any("password" in e for e in errors)

    def test_validate_config_ok(self, plugin):
        errors = plugin.validate_config({"email": "a@b.c", "password": "x"})
        assert errors == []

    @patch("plugins.fi_collar.requests.Session")
    def test_fetch_data_success(self, mock_session_cls, configured_plugin):
        sess = Mock()
        sess.headers = {}
        sess.post.side_effect = [
            _make_response({}),                  # login
            _make_response(PETS_RESPONSE),        # pets
            _make_response(STATS_RESPONSE),       # stats
        ]
        mock_session_cls.return_value = sess

        result = configured_plugin.fetch_data()

        assert result.available is True
        assert result.error is None
        assert result.data["pet_name"] == "Daisy"
        assert result.data["steps"] == "8421"
        assert result.data["step_goal"] == "10000"
        assert result.data["steps_pct"] == "84%"
        assert result.data["distance_m"] == "4232"
        assert result.data["sleep_hours"] == "8h 12m"
        assert result.data["nap_hours"] == "1h 45m"
        assert result.data["total_rest_hours"] == "9h 57m"

    @patch("plugins.fi_collar.requests.Session")
    def test_fetch_data_picks_preferred_pet(self, mock_session_cls, configured_plugin):
        configured_plugin.config["pet_name"] = "rex"
        captured_vars = {}

        def post(url, *_, **kwargs):
            body = kwargs.get("json") or {}
            if url.endswith("/auth/login"):
                return _make_response({})
            if "currentUser" in (body.get("query") or ""):
                return _make_response(PETS_RESPONSE)
            captured_vars.update(body.get("variables") or {})
            return _make_response(STATS_RESPONSE)

        sess = Mock()
        sess.headers = {}
        sess.post.side_effect = post
        mock_session_cls.return_value = sess

        result = configured_plugin.fetch_data()

        assert result.available is True
        assert captured_vars.get("petId") == "pet-456"

    @patch("plugins.fi_collar.requests.Session")
    def test_fetch_data_no_pets(self, mock_session_cls, configured_plugin):
        sess = Mock()
        sess.headers = {}
        sess.post.side_effect = [
            _make_response({}),
            _make_response({"data": {"currentUser": {"userHouseholds": []}}}),
        ]
        mock_session_cls.return_value = sess

        result = configured_plugin.fetch_data()

        assert result.available is False
        assert "No Fi pets" in result.error

    def test_fetch_data_missing_credentials(self, plugin):
        plugin.config = {}
        result = plugin.fetch_data()
        assert result.available is False
        assert "required" in result.error.lower()

    @patch("plugins.fi_collar.requests.Session")
    def test_fetch_data_network_error(self, mock_session_cls, configured_plugin):
        import requests as req_mod
        sess = Mock()
        sess.headers = {}
        sess.post.side_effect = req_mod.exceptions.ConnectionError("network down")
        mock_session_cls.return_value = sess

        result = configured_plugin.fetch_data()

        assert result.available is False
        assert result.error is not None

    @patch("plugins.fi_collar.requests.Session")
    def test_fetch_data_missing_sleep_amounts(self, mock_session_cls, configured_plugin):
        stats_no_sleep = json.loads(json.dumps(STATS_RESPONSE))
        stats_no_sleep["data"]["pet"]["dailyRest"]["restSummaries"][0]["data"] = {
            "__typename": "OtherRestData"
        }
        sess = Mock()
        sess.headers = {}
        sess.post.side_effect = [
            _make_response({}),
            _make_response(PETS_RESPONSE),
            _make_response(stats_no_sleep),
        ]
        mock_session_cls.return_value = sess

        result = configured_plugin.fetch_data()

        assert result.available is True
        assert result.data["sleep_hours"] == "0h"
        assert result.data["nap_hours"] == "0h"


class TestHelpers:

    def test_fmt_duration_zero(self):
        assert _fmt_duration(0) == "0h"

    def test_fmt_duration_minutes_only(self):
        assert _fmt_duration(45 * 60) == "45m"

    def test_fmt_duration_hours_and_minutes(self):
        assert _fmt_duration(8 * 3600 + 12 * 60) == "8h 12m"

    def test_extract_rest_empty(self):
        assert _extract_rest({}) == (0, 0)
        assert _extract_rest({"restSummaries": []}) == (0, 0)

    def test_extract_rest_sums_by_type(self):
        payload = {
            "restSummaries": [
                {
                    "data": {
                        "sleepAmounts": [
                            {"type": "SLEEP", "duration": 100},
                            {"type": "SLEEP", "duration": 200},
                            {"type": "NAP", "duration": 50},
                            {"type": "UNKNOWN", "duration": 999},
                        ]
                    }
                }
            ]
        }
        assert _extract_rest(payload) == (300, 50)
