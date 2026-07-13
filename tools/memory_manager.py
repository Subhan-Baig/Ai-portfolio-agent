"""
tools/memory_manager.py
========================
Memory Manager - Handles all persistent memory for the Portfolio Agent.

The memory system is the agent's "long-term brain". It remembers:
  - Your preferences (writing style, theme, etc.)
  - Every change made to your portfolio
  - Previous AI suggestions and analyses
  - Notes the agent makes about your portfolio
  - All project history

All data is stored in memory/memory.json — no database required!

Author: Portfolio AI Agent
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Module-level logger (logs messages from this file)
logger = logging.getLogger(__name__)

# Path to the memory file (relative to project root)
MEMORY_FILE = Path("memory/memory.json")

# ─────────────────────────────────────────────────────────────
# DEFAULT MEMORY STRUCTURE
# This is used when the agent runs for the very first time.
# ─────────────────────────────────────────────────────────────
DEFAULT_MEMORY: Dict[str, Any] = {
    # What the user prefers (can be updated via the agent)
    "user_preferences": {
        "theme": "dark",
        "writing_style": "professional",
        "description_length": "short",
        "auto_backup": True,
        "confirm_before_changes": True,
        "language": "english",
    },

    # Portfolio-specific preferences
    "portfolio_preferences": {
        "sections_order": [],
        "highlight_projects": [],
        "primary_skills": [],
        "target_roles": [],
    },

    # Full history of every change/action performed
    "portfolio_history": [],

    # List of all projects added via the agent
    "projects_added": [],

    # Internal notes the agent stores about your portfolio
    "agent_notes": [],

    # The 10 most recent actions (quick-access list)
    "last_actions": [],

    # History of AI analyses (last 5 kept)
    "analysis_history": [],

    # History of recommendations given to the user
    "recommendations_history": [],

    # Writing style learned from your portfolio content
    "learned_style": {
        "tone": "",
        "keywords": [],
        "avoided_words": [],
        "formatting_preferences": {},
    },

    "created_at": datetime.now().isoformat(),
    "last_updated": datetime.now().isoformat(),
    "version": "1.0.0",
}


class MemoryManager:
    """
    Manages all memory operations for the Portfolio Agent.

    Usage:
        mem = MemoryManager()
        prefs = mem.get_preferences()
        mem.add_history("analysis", {"score": 8, "summary": "..."})
        mem.save_memory()
    """

    def __init__(self) -> None:
        """Initialize the Memory Manager.

        Creates the memory directory and file if they don't exist yet.
        """
        self.memory_file = MEMORY_FILE

        # Ensure memory/ directory exists
        self.memory_file.parent.mkdir(parents=True, exist_ok=True)

        # Create memory file if this is the first run
        if not self.memory_file.exists():
            logger.info("First run detected — creating fresh memory file...")
            self._initialize_memory()

        # Load memory into this instance
        self.memory: Dict[str, Any] = self.load_memory()
        logger.info("✅ Memory Manager ready")

    # ─────────────────────────────────────────────────────────────
    # PRIVATE HELPERS
    # ─────────────────────────────────────────────────────────────

    def _initialize_memory(self) -> None:
        """Write the default memory structure to disk."""
        fresh = DEFAULT_MEMORY.copy()
        fresh["created_at"] = datetime.now().isoformat()
        fresh["last_updated"] = datetime.now().isoformat()

        with open(self.memory_file, "w", encoding="utf-8") as f:
            json.dump(fresh, f, indent=2, ensure_ascii=False)

        logger.info("📝 Fresh memory.json created")

    # ─────────────────────────────────────────────────────────────
    # PUBLIC METHODS
    # ─────────────────────────────────────────────────────────────

    def load_memory(self) -> Dict[str, Any]:
        """Load and return memory from the JSON file.

        Returns:
            Dictionary containing all stored memory data.
            Falls back to default memory if the file is corrupted.
        """
        try:
            with open(self.memory_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            logger.debug("Memory loaded from disk")
            return data

        except json.JSONDecodeError as e:
            logger.error(f"❌ Memory file corrupted: {e}")
            logger.warning("⚠️  Rebuilding memory with defaults...")
            self._initialize_memory()
            return DEFAULT_MEMORY.copy()

        except FileNotFoundError:
            logger.warning("Memory file not found — reinitializing...")
            self._initialize_memory()
            return DEFAULT_MEMORY.copy()

        except Exception as e:
            logger.error(f"❌ Unexpected error loading memory: {e}")
            return DEFAULT_MEMORY.copy()

    def save_memory(self) -> bool:
        """Persist current in-memory data to disk.

        Always call this after any change to self.memory.

        Returns:
            True if saved successfully, False otherwise.
        """
        try:
            self.memory["last_updated"] = datetime.now().isoformat()
            with open(self.memory_file, "w", encoding="utf-8") as f:
                json.dump(self.memory, f, indent=2, ensure_ascii=False)
            logger.debug("💾 Memory saved to disk")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to save memory: {e}")
            return False

    def update_memory(self, key: str, value: Any) -> bool:
        """Update a single key in memory (supports dot-notation for nesting).

        Examples:
            mem.update_memory("user_preferences.theme", "light")
            mem.update_memory("portfolio_preferences.target_roles", ["Backend Dev"])

        Args:
            key:   Dot-separated path, e.g. "user_preferences.writing_style"
            value: New value to store at that path.

        Returns:
            True on success, False on failure.
        """
        try:
            parts = key.split(".")
            target = self.memory

            # Walk down the nested dict, creating missing keys as we go
            for part in parts[:-1]:
                if part not in target:
                    target[part] = {}
                target = target[part]

            # Set the final value
            target[parts[-1]] = value

            return self.save_memory()

        except Exception as e:
            logger.error(f"❌ Failed to update memory key '{key}': {e}")
            return False

    def add_history(self, action: str, details: Dict[str, Any]) -> bool:
        """Record an agent action in the history log.

        Args:
            action:  Short action type, e.g. "analysis", "edit_section", "backup"
            details: Dictionary with any relevant details about the action.

        Returns:
            True on success, False on failure.
        """
        entry = {
            "action": action,
            "timestamp": datetime.now().isoformat(),
            "details": details,
        }

        # Append to full history (never truncated)
        self.memory.setdefault("portfolio_history", []).append(entry)

        # Update last_actions (keep only the 10 most recent)
        self.memory.setdefault("last_actions", []).append(
            {"action": action, "timestamp": datetime.now().isoformat()}
        )
        self.memory["last_actions"] = self.memory["last_actions"][-10:]

        return self.save_memory()

    def get_preferences(self) -> Dict[str, Any]:
        """Return the user's stored preferences.

        Returns:
            A dictionary of preference key-value pairs.
            Falls back to defaults if preferences aren't in memory.
        """
        return self.memory.get(
            "user_preferences", DEFAULT_MEMORY["user_preferences"].copy()
        )

    def store_agent_note(self, note: str, category: str = "general") -> bool:
        """Save an internal note written by the AI agent.

        These notes help the agent remember observations across sessions.

        Args:
            note:     The text of the note.
            category: Label such as "analysis", "suggestion", "warning", "seo".

        Returns:
            True on success, False on failure.
        """
        note_entry = {
            "note": note,
            "category": category,
            "timestamp": datetime.now().isoformat(),
        }
        self.memory.setdefault("agent_notes", []).append(note_entry)
        return self.save_memory()

    def get_previous_actions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Return the most recent agent actions (newest first).

        Args:
            limit: Maximum number of entries to return.

        Returns:
            List of action records, most-recent first.
        """
        history = self.memory.get("portfolio_history", [])
        return list(reversed(history[-limit:]))

    def add_project(self, project_info: Dict[str, Any]) -> bool:
        """Track a new project that was added to the portfolio.

        Args:
            project_info: Dictionary with project name, description, tech stack, etc.

        Returns:
            True on success, False on failure.
        """
        project_entry = {**project_info, "added_at": datetime.now().isoformat()}
        self.memory.setdefault("projects_added", []).append(project_entry)
        return self.save_memory()

    def update_learned_style(self, style_data: Dict[str, Any]) -> bool:
        """Update the writing style the agent has learned from your portfolio.

        Args:
            style_data: Dict with keys like "tone", "keywords", "avoided_words".

        Returns:
            True on success, False on failure.
        """
        self.memory.setdefault("learned_style", {}).update(style_data)
        return self.save_memory()

    def save_analysis(self, analysis: Dict[str, Any]) -> bool:
        """Save a portfolio analysis result to memory (keeps last 5).

        Args:
            analysis: The analysis result dictionary from LLMManager.

        Returns:
            True on success, False on failure.
        """
        entry = {"timestamp": datetime.now().isoformat(), "data": analysis}
        history = self.memory.setdefault("analysis_history", [])
        history.append(entry)

        # Only keep the last 5 analyses to avoid bloating memory.json
        self.memory["analysis_history"] = history[-5:]

        return self.save_memory()

    def save_recommendation(self, section: str, recommendation: str) -> bool:
        """Save an AI recommendation to history so it isn't lost.

        Args:
            section:        Portfolio section the recommendation is for.
            recommendation: The recommendation text from the AI.

        Returns:
            True on success, False on failure.
        """
        entry = {
            "section": section,
            "recommendation": recommendation,
            "timestamp": datetime.now().isoformat(),
        }
        self.memory.setdefault("recommendations_history", []).append(entry)

        # Keep last 20 recommendations
        self.memory["recommendations_history"] = self.memory[
            "recommendations_history"
        ][-20:]

        return self.save_memory()

    def get_analysis_history(self) -> List[Dict[str, Any]]:
        """Return all stored portfolio analyses.

        Returns:
            List of analysis entries (oldest first).
        """
        return self.memory.get("analysis_history", [])

    def display_summary(self) -> None:
        """Print a human-readable summary of what's stored in memory."""
        from colorama import Fore, Style

        print(f"\n{Fore.CYAN}{'═'*52}")
        print(f"  🧠  MEMORY SUMMARY")
        print(f"{'═'*52}{Style.RESET_ALL}")

        created = self.memory.get("created_at", "unknown")[:19].replace("T", " ")
        updated = self.memory.get("last_updated", "unknown")[:19].replace("T", " ")

        print(f"  📅 Memory created : {created}")
        print(f"  🔄 Last updated   : {updated}")
        print(f"  📝 Total actions  : {len(self.memory.get('portfolio_history', []))}")
        print(f"  🚀 Projects added : {len(self.memory.get('projects_added', []))}")
        print(f"  💡 Agent notes    : {len(self.memory.get('agent_notes', []))}")
        print(f"  📊 Analyses done  : {len(self.memory.get('analysis_history', []))}")

        print(f"\n{Fore.YELLOW}  🎨 USER PREFERENCES:{Style.RESET_ALL}")
        for k, v in self.get_preferences().items():
            print(f"     • {k}: {v}")

        print(f"\n{Fore.YELLOW}  ⏰ RECENT ACTIONS (last 5):{Style.RESET_ALL}")
        recent = self.get_previous_actions(5)
        if recent:
            for act in recent:
                ts = act.get("timestamp", "")[:19].replace("T", " ")
                print(f"     • [{ts}] {act.get('action', '?')}")
        else:
            print("     • No actions recorded yet")

        # Show any agent notes
        notes = self.memory.get("agent_notes", [])
        if notes:
            print(f"\n{Fore.YELLOW}  📌 LATEST AGENT NOTES (last 3):{Style.RESET_ALL}")
            for note in notes[-3:]:
                ts = note.get("timestamp", "")[:10]
                print(f"     • [{ts}] [{note.get('category','?')}] {note.get('note','')[:80]}")

        print(f"{Fore.CYAN}{'═'*52}{Style.RESET_ALL}\n")
