"""Fi Smart Dog Collar plugin for FiestaBoard.

Fetches daily step count and sleep stats from the (unofficial) Fi GraphQL API
at api.tryfi.com. Auth flow and queries derived from the pytryfi library used
by the hass-tryfi Home Assistant integration.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import requests

from src.plugins.base import PluginBase, PluginResult

logger = logging.getLogger(__name__)

LOGIN_URL = "https://api.tryfi.com/auth/login"
GRAPHQL_URL = "https://api.tryfi.com/graphql"
USER_AGENT = (
    "FiestaBoard Fi Collar Plugin "
    "(https://github.com/Fiestaboard/fiestaboard-plugin--fi-collar)"
)

PETS_QUERY = """
query {
  currentUser {
    userHouseholds {
      household {
        pets {
          id
          name
        }
      }
    }
  }
}
"""

STATS_QUERY = """
query GetPetStats($petId: String!) {
  pet(id: $petId) {
    dailyStat: currentActivitySummary(period: DAILY) {
      totalSteps
      stepGoal
      totalDistance
    }
    dailyRest: restSummaryFeed(cursor: null, period: DAILY, limit: 1) {
      restSummaries {
        start
        end
        data {
          __typename
          ... on ConcreteRestSummaryData {
            sleepAmounts {
              type
              duration
            }
          }
        }
      }
    }
  }
}
"""


class FiCollarPlugin(PluginBase):
    """Fi Smart Dog Collar plugin."""

    @property
    def plugin_id(self) -> str:
        return "fi_collar"

    def fetch_data(self) -> PluginResult:
        try:
            email = self.config.get("email")
            password = self.config.get("password")
            if not email or not password:
                return PluginResult(
                    available=False,
                    error="Fi account email and password are required",
                )

            session = requests.Session()
            session.headers.update({"User-Agent": USER_AGENT})

            # Login: REST endpoint, form-encoded body, session cookies carry auth.
            login_resp = session.post(
                LOGIN_URL,
                data={"email": email, "password": password},
                timeout=15,
            )
            login_resp.raise_for_status()

            preferred = (self.config.get("pet_name") or "").strip().lower()
            pet_id, pet_name = self._select_pet(session, preferred)
            if not pet_id:
                return PluginResult(
                    available=False,
                    error="No Fi pets found on this account",
                )

            stats_resp = session.post(
                GRAPHQL_URL,
                json={"query": STATS_QUERY, "variables": {"petId": pet_id}},
                headers={"Content-Type": "application/json"},
                timeout=15,
            )
            stats_resp.raise_for_status()
            pet = ((stats_resp.json().get("data") or {}).get("pet")) or {}

            daily = pet.get("dailyStat") or {}
            steps = int(daily.get("totalSteps") or 0)
            step_goal = int(daily.get("stepGoal") or 0)
            distance_m = int(round(float(daily.get("totalDistance") or 0)))
            steps_pct = (
                int(round(100 * steps / step_goal)) if step_goal else 0
            )

            sleep_sec, nap_sec = _extract_rest(pet.get("dailyRest") or {})

            return PluginResult(
                available=True,
                data={
                    "pet_name": (pet_name or "")[:22],
                    "steps": str(steps)[:22],
                    "step_goal": str(step_goal)[:22],
                    "steps_pct": f"{steps_pct}%"[:22],
                    "distance_m": str(distance_m)[:22],
                    "sleep_hours": _fmt_duration(sleep_sec),
                    "nap_hours": _fmt_duration(nap_sec),
                    "total_rest_hours": _fmt_duration(sleep_sec + nap_sec),
                },
            )
        except requests.HTTPError as e:
            logger.exception("Fi API HTTP error")
            return PluginResult(available=False, error=f"HTTP error: {e}")
        except Exception as e:
            logger.exception("Error fetching Fi collar data")
            return PluginResult(available=False, error=str(e))

    def _select_pet(
        self, session: requests.Session, preferred_lower: str
    ) -> Tuple[Optional[str], Optional[str]]:
        resp = session.post(
            GRAPHQL_URL,
            json={"query": PETS_QUERY},
            headers={"Content-Type": "application/json"},
            timeout=15,
        )
        resp.raise_for_status()
        households = (
            ((resp.json().get("data") or {}).get("currentUser") or {})
            .get("userHouseholds")
            or []
        )
        pets: List[Tuple[str, str]] = []
        for h in households:
            for p in ((h.get("household") or {}).get("pets") or []):
                pid = p.get("id")
                if pid:
                    pets.append((pid, p.get("name") or ""))
        if not pets:
            return None, None
        if preferred_lower:
            for pid, name in pets:
                if name.lower() == preferred_lower:
                    return pid, name
        return pets[0]

    def validate_config(self, config: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        if not config.get("email"):
            errors.append("email is required")
        if not config.get("password"):
            errors.append("password is required")
        return errors

    def cleanup(self) -> None:
        pass


def _extract_rest(daily_rest: Dict[str, Any]) -> Tuple[int, int]:
    """Return (sleep_seconds, nap_seconds) from a restSummaryFeed payload."""
    summaries = daily_rest.get("restSummaries") or []
    if not summaries:
        return 0, 0
    amounts = (summaries[0].get("data") or {}).get("sleepAmounts") or []
    sleep_sec = 0
    nap_sec = 0
    for a in amounts:
        dur = int(a.get("duration") or 0)
        t = (a.get("type") or "").upper()
        if t == "SLEEP":
            sleep_sec += dur
        elif t == "NAP":
            nap_sec += dur
    return sleep_sec, nap_sec


def _fmt_duration(seconds: int) -> str:
    """Format a duration in seconds as '8h 12m' (or '45m' if under an hour)."""
    if seconds <= 0:
        return "0h"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    if h:
        return f"{h}h {m}m"
    return f"{m}m"
