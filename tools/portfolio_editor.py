"""
tools/portfolio_editor.py
==========================
Portfolio Editor - Safely modifies portfolio files with backup & restore.

This module handles ALL write operations on your portfolio.
Safety principles:
  ✅ Always create a backup BEFORE making any change
  ✅ Show the proposed change and ask for confirmation
  ✅ Log every modification
  ✅ Restore from backup if something goes wrong
  ✅ Never overwrite backup files

How it works:
  1. backup_files()  — copies target files to backups/<timestamp>/
  2. update_content() — modifies the HTML in-memory, then writes it
  3. restore_backup() — copies backup files back if you want to undo

Author: Portfolio AI Agent
"""

import logging
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

# Where backups are stored
BACKUP_DIR = Path("backups")

# How many backups to keep before auto-pruning (oldest deleted first)
MAX_BACKUPS = 20


class PortfolioEditor:
    """
    Safely edits portfolio HTML/CSS/JS files.

    Always call backup_files() before making changes!

    Usage:
        editor = PortfolioEditor()
        backup_path = editor.backup_files(html_path)
        success = editor.update_section(html_path, "about", new_text)
        # If you want to undo:
        editor.restore_backup(backup_path, html_path)
    """

    def __init__(self) -> None:
        """Initialize the Portfolio Editor."""
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        logger.info("✅ Portfolio Editor ready")

    # ─────────────────────────────────────────────────────────────
    # BACKUP & RESTORE
    # ─────────────────────────────────────────────────────────────

    def backup_files(self, *file_paths: Path) -> Path:
        """Create timestamped backups of one or more files.

        Args:
            *file_paths: One or more Path objects pointing to files to back up.

        Returns:
            Path to the backup directory created for this session.

        Example:
            backup_dir = editor.backup_files(Path("index.html"), Path("style.css"))
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_session_dir = BACKUP_DIR / timestamp
        backup_session_dir.mkdir(parents=True, exist_ok=True)

        backed_up: List[str] = []

        for fpath in file_paths:
            fpath = Path(fpath)
            if not fpath.exists():
                logger.warning(f"⚠️  Cannot back up (file not found): {fpath}")
                continue

            try:
                dest = backup_session_dir / fpath.name
                shutil.copy2(fpath, dest)
                backed_up.append(fpath.name)
                logger.info(f"   💾 Backed up: {fpath.name} → {dest}")
            except Exception as e:
                logger.error(f"❌ Backup failed for {fpath.name}: {e}")
                raise

        if backed_up:
            # Write a manifest so we know which original paths these came from
            manifest = {
                "timestamp": timestamp,
                "files": {
                    fpath.name: str(Path(fpath).resolve())
                    for fpath in file_paths
                    if Path(fpath).exists()
                },
            }
            import json
            with open(backup_session_dir / "_manifest.json", "w") as f:
                json.dump(manifest, f, indent=2)

            logger.info(
                f"✅ Backup complete: {len(backed_up)} file(s) → {backup_session_dir}"
            )

        # Prune old backups if we've exceeded the limit
        self._prune_old_backups()

        return backup_session_dir

    def restore_backup(self, backup_dir: Path, *target_files: Path) -> bool:
        """Restore files from a previous backup.

        Args:
            backup_dir:    The backup session directory (returned by backup_files).
            *target_files: The original file paths to restore to.
                           If omitted, restores all files from the backup.

        Returns:
            True if all files were restored successfully.
        """
        backup_dir = Path(backup_dir)

        if not backup_dir.exists():
            logger.error(f"❌ Backup directory not found: {backup_dir}")
            return False

        # If specific targets given, restore just those
        if target_files:
            files_to_restore = [(f, backup_dir / Path(f).name) for f in target_files]
        else:
            # Read manifest to get original paths
            manifest_path = backup_dir / "_manifest.json"
            if manifest_path.exists():
                import json
                with open(manifest_path) as f:
                    manifest = json.load(f)
                files_to_restore = [
                    (Path(orig), backup_dir / fname)
                    for fname, orig in manifest.get("files", {}).items()
                ]
            else:
                logger.error("No manifest found and no target files specified.")
                return False

        all_ok = True
        for orig_path, backup_path in files_to_restore:
            if not backup_path.exists():
                logger.warning(f"⚠️  Backup file not found: {backup_path}")
                all_ok = False
                continue
            try:
                shutil.copy2(backup_path, orig_path)
                logger.info(f"   ✅ Restored: {backup_path.name} → {orig_path}")
            except Exception as e:
                logger.error(f"❌ Failed to restore {backup_path.name}: {e}")
                all_ok = False

        return all_ok

    def list_backups(self) -> List[Dict[str, Any]]:
        """Return a list of all available backup sessions.

        Returns:
            List of dicts with "timestamp", "path", and "files" keys.
        """
        backups = []
        import json

        for entry in sorted(BACKUP_DIR.iterdir()):
            if entry.is_dir() and not entry.name.startswith("."):
                manifest_path = entry / "_manifest.json"
                files = []
                if manifest_path.exists():
                    try:
                        with open(manifest_path) as f:
                            data = json.load(f)
                        files = list(data.get("files", {}).keys())
                    except Exception:
                        pass

                backups.append({
                    "timestamp": entry.name,
                    "path": entry,
                    "files": files,
                })

        return list(reversed(backups))  # newest first

    # ─────────────────────────────────────────────────────────────
    # CONTENT EDITING
    # ─────────────────────────────────────────────────────────────

    def update_section(
        self,
        html_file: Path,
        section_id: str,
        new_content: str,
        preserve_wrapper: bool = True,
    ) -> Tuple[bool, str]:
        """Replace the text content inside a specific section element.

        The section is found by its HTML id attribute.
        By default, the section wrapper element and all its attributes
        are preserved — only the inner content is replaced.

        Args:
            html_file:       Path to the HTML file to modify.
            section_id:      The id attribute of the target section (e.g. "about").
            new_content:     New HTML/text to place inside the section.
            preserve_wrapper: If True, keep the <section> tag itself unchanged.

        Returns:
            Tuple of (success: bool, message: str).
        """
        html_file = Path(html_file)

        try:
            with open(html_file, "r", encoding="utf-8", errors="replace") as f:
                original_html = f.read()
        except Exception as e:
            return False, f"Could not read file: {e}"

        soup = BeautifulSoup(original_html, "lxml")
        element = soup.find(id=section_id)

        if not element:
            return False, f"No element with id='{section_id}' found in {html_file.name}"

        # Record what the section looked like before
        old_html = str(element)

        if preserve_wrapper:
            # Replace only the inner content, keep the wrapper element
            element.clear()
            element.append(BeautifulSoup(new_content, "lxml"))
        else:
            # Replace the entire element
            new_element = BeautifulSoup(new_content, "lxml")
            element.replace_with(new_element)

        # Write modified HTML back to disk
        new_html = soup.prettify(formatter="html5")

        try:
            with open(html_file, "w", encoding="utf-8") as f:
                f.write(new_html)
        except Exception as e:
            return False, f"Could not write file: {e}"

        logger.info(f"✅ Section '{section_id}' updated in {html_file.name}")
        return True, f"Section '{section_id}' updated successfully."

    def update_content(
        self, html_file: Path, changes: Dict[str, str]
    ) -> Tuple[bool, List[str]]:
        """Apply multiple content changes to an HTML file in one pass.

        Args:
            html_file: Path to the HTML file to modify.
            changes:   Dict mapping section_id → new inner HTML content.

        Returns:
            Tuple of (overall_success, list_of_result_messages).
        """
        html_file = Path(html_file)

        try:
            with open(html_file, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception as e:
            return False, [f"Could not read file: {e}"]

        soup = BeautifulSoup(html, "lxml")
        results: List[str] = []
        any_success = False

        for section_id, new_inner_html in changes.items():
            element = soup.find(id=section_id)
            if element:
                element.clear()
                element.append(BeautifulSoup(new_inner_html, "lxml"))
                results.append(f"  ✅ Updated section: #{section_id}")
                any_success = True
            else:
                results.append(f"  ⚠️  Section not found: #{section_id}")

        if any_success:
            try:
                with open(html_file, "w", encoding="utf-8") as f:
                    f.write(soup.prettify(formatter="html5"))
                logger.info(f"✅ {len([r for r in results if '✅' in r])} section(s) updated")
            except Exception as e:
                return False, results + [f"  ❌ Write failed: {e}"]

        return any_success, results

    def add_project(
        self,
        html_file: Path,
        projects_section_id: str,
        project_html: str,
    ) -> Tuple[bool, str]:
        """Append a new project card to the projects section.

        Args:
            html_file:            Path to the HTML file.
            projects_section_id:  The id of the projects container (e.g. "projects").
            project_html:         The full HTML snippet for the new project card.

        Returns:
            Tuple of (success, message).
        """
        html_file = Path(html_file)

        try:
            with open(html_file, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception as e:
            return False, f"Could not read file: {e}"

        soup = BeautifulSoup(html, "lxml")

        # Try to find the projects grid/container inside the section
        section = soup.find(id=projects_section_id)
        if not section:
            return False, f"Projects section '#{projects_section_id}' not found."

        # Look for a common projects grid container inside the section
        grid = (
            section.find(class_=re.compile(r"(grid|projects?-grid|cards?|container)", re.I))
            or section
        )

        # Append the new project card
        new_card = BeautifulSoup(project_html, "lxml")
        grid.append(new_card)

        try:
            with open(html_file, "w", encoding="utf-8") as f:
                f.write(soup.prettify(formatter="html5"))
        except Exception as e:
            return False, f"Could not write file: {e}"

        logger.info("✅ New project card added to portfolio")
        return True, "Project added successfully to the portfolio."

    def update_meta_tags(
        self,
        html_file: Path,
        title: Optional[str] = None,
        description: Optional[str] = None,
        keywords: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Update the page's <title> and meta tags.

        Args:
            html_file:   Path to the HTML file.
            title:       New page title (optional).
            description: New meta description (optional).
            keywords:    New meta keywords (optional).

        Returns:
            Tuple of (success, message).
        """
        html_file = Path(html_file)

        try:
            with open(html_file, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception as e:
            return False, f"Could not read file: {e}"

        soup = BeautifulSoup(html, "lxml")
        changes_made: List[str] = []

        # Update <title>
        if title:
            title_tag = soup.find("title")
            if title_tag:
                title_tag.string = title
            else:
                new_title = soup.new_tag("title")
                new_title.string = title
                soup.head.append(new_title)
            changes_made.append(f"title: '{title}'")

        # Update meta description
        if description:
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc:
                meta_desc["content"] = description
            else:
                new_meta = soup.new_tag("meta", attrs={
                    "name": "description", "content": description
                })
                soup.head.append(new_meta)
            changes_made.append("meta description")

        # Update meta keywords
        if keywords:
            meta_kw = soup.find("meta", attrs={"name": "keywords"})
            if meta_kw:
                meta_kw["content"] = keywords
            else:
                new_meta = soup.new_tag("meta", attrs={
                    "name": "keywords", "content": keywords
                })
                soup.head.append(new_meta)
            changes_made.append("meta keywords")

        if not changes_made:
            return False, "No changes specified for meta tags."

        try:
            with open(html_file, "w", encoding="utf-8") as f:
                f.write(soup.prettify(formatter="html5"))
        except Exception as e:
            return False, f"Could not write file: {e}"

        msg = f"Updated: {', '.join(changes_made)}"
        logger.info(f"✅ Meta tags updated: {msg}")
        return True, msg

    def preview_change(
        self, html_file: Path, section_id: str, new_content: str
    ) -> str:
        """Return a side-by-side diff preview of a proposed change.

        Does NOT write anything — purely for showing the user what will change.

        Args:
            html_file:   Path to the HTML file.
            section_id:  The section id to preview.
            new_content: The proposed new content.

        Returns:
            A formatted string showing current vs proposed content.
        """
        try:
            with open(html_file, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception as e:
            return f"Could not read file for preview: {e}"

        soup = BeautifulSoup(html, "lxml")
        element = soup.find(id=section_id)

        if not element:
            return f"Section #{section_id} not found in {html_file.name}"

        # Get current text content
        current_text = element.get_text(separator=" ", strip=True)
        current_text = re.sub(r"\s+", " ", current_text)[:600]

        # Get proposed text content
        proposed_soup = BeautifulSoup(new_content, "lxml")
        proposed_text = proposed_soup.get_text(separator=" ", strip=True)
        proposed_text = re.sub(r"\s+", " ", proposed_text)[:600]

        preview = (
            f"\n{'─'*55}\n"
            f"📄 SECTION: #{section_id}\n"
            f"{'─'*55}\n"
            f"CURRENT CONTENT:\n{current_text}\n\n"
            f"PROPOSED CONTENT:\n{proposed_text}\n"
            f"{'─'*55}\n"
        )
        return preview

    # ─────────────────────────────────────────────────────────────
    # PROJECT CARD GENERATOR
    # ─────────────────────────────────────────────────────────────

    def generate_project_card_html(
        self,
        name: str,
        description: str,
        tech_stack: List[str],
        github_url: str = "",
        live_url: str = "",
        image_url: str = "",
    ) -> str:
        """Generate a styled HTML project card snippet.

        The card uses generic CSS classes that most portfolios already have.
        You can customize the HTML template to match your portfolio's style.

        Args:
            name:        Project name.
            description: Project description (1-3 sentences).
            tech_stack:  List of technologies used.
            github_url:  Link to GitHub repository (optional).
            live_url:    Link to live demo (optional).
            image_url:   URL of project screenshot (optional).

        Returns:
            HTML string for a project card.
        """
        tech_tags = "".join(
            f'<span class="tech-tag">{tech}</span>'
            for tech in tech_stack
        )

        links = ""
        if github_url:
            links += f'<a href="{github_url}" target="_blank" class="btn-link">GitHub</a>'
        if live_url:
            links += f'<a href="{live_url}" target="_blank" class="btn-link">Live Demo</a>'

        image_html = (
            f'<img src="{image_url}" alt="{name}" class="project-img" loading="lazy">'
            if image_url else ""
        )

        card_html = f"""
<div class="project-card" data-generated="portfolio-agent">
  {image_html}
  <div class="project-content">
    <h3 class="project-title">{name}</h3>
    <p class="project-description">{description}</p>
    <div class="tech-stack">{tech_tags}</div>
    <div class="project-links">{links}</div>
  </div>
</div>
"""
        return card_html

    # ─────────────────────────────────────────────────────────────
    # PRIVATE HELPERS
    # ─────────────────────────────────────────────────────────────

    def _prune_old_backups(self) -> None:
        """Delete the oldest backup sessions if we have too many."""
        try:
            sessions = sorted(
                [d for d in BACKUP_DIR.iterdir() if d.is_dir()],
                key=lambda d: d.name  # names are timestamps, so sort = chronological
            )
            while len(sessions) > MAX_BACKUPS:
                oldest = sessions.pop(0)
                shutil.rmtree(oldest)
                logger.debug(f"   Pruned old backup: {oldest.name}")
        except Exception as e:
            logger.debug(f"Could not prune backups: {e}")
