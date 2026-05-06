import json
import os
from datetime import datetime, timezone
from pathlib import Path


class UserProfileStore:
    """JSON file-backed user profile storage. One JSON file per user."""

    DEFAULT_PROFILE = {
        "experience_level": "unknown",
        "portfolio_segments": [],
        "preferred_detail_level": "verbose",
        "preferred_review_mode": "full-walkthrough",
        "profiling_complete": False,
        "session_count": 0,
    }

    def __init__(self, profiles_dir: str = "data/profiles"):
        self.profiles_dir = Path(profiles_dir)
        self.profiles_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, user_id: str) -> Path:
        safe_id = user_id.replace("/", "_").replace("\\", "_")
        return self.profiles_dir / f"{safe_id}.json"

    def get_profile(self, user_id: str) -> dict | None:
        path = self._path(user_id)
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return None

    def save_profile(self, user_id: str, profile: dict) -> None:
        profile["user_id"] = user_id
        profile["last_interaction"] = datetime.now(timezone.utc).isoformat()
        with open(self._path(user_id), "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2)

    def get_or_create(self, user_id: str) -> dict:
        profile = self.get_profile(user_id)
        if not profile:
            profile = {**self.DEFAULT_PROFILE, "user_id": user_id, "session_count": 0}
            self.save_profile(user_id, profile)
        return profile

    def update_from_profiling(self, user_id: str, profiling_result: dict) -> dict:
        profile = self.get_or_create(user_id)
        profile["experience_level"] = profiling_result.get("experience_level", "junior")
        profile["preferred_mode"] = profiling_result.get("preferred_mode", "full-walkthrough")
        profile["profiling_complete"] = True
        profile["session_count"] = profile.get("session_count", 0) + 1
        self.save_profile(user_id, profile)
        return profile

    def increment_session(self, user_id: str) -> dict:
        profile = self.get_or_create(user_id)
        profile["session_count"] = profile.get("session_count", 0) + 1
        self.save_profile(user_id, profile)
        return profile
