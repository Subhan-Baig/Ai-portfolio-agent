"""
This is the file you run. It provides a clean interactive CLI that lets you:
  1. Analyze your portfolio with Google Gemini AI
  2. Edit specific sections with AI assistance
  3. View AI-generated suggestions
  4. Manage Git version control
  5. Inspect the agent's memory
  6. Update your preferences
  7. Generate blog posts
"""

import logging
import os
import sys
import textwrap
from datetime import datetime
from pathlib import Path

try:
    from colorama import Fore, Style, init as colorama_init
    colorama_init(autoreset=True)
except ImportError:
    class _Stub:
        def __getattr__(self, _): return ""
    Fore = Style = _Stub()

from dotenv import load_dotenv
load_dotenv()

from tools.memory_manager import MemoryManager
from tools.llm_manager import LLMManager
from tools.portfolio_reader import PortfolioReader
from tools.portfolio_editor import PortfolioEditor
from tools.git_manager import GitManager

# ─────────────────────────────────────────────────────────────
# LOGGING SETUP
# ─────────────────────────────────────────────────────────────

def setup_logging() -> logging.Logger:
    """Configure file + console logging.

    Logs go to:
      - Console   : INFO and above (clean, human-readable)
      - File      : DEBUG and above (full detail for debugging)

    Returns:
        The root logger.
    """
    log_level_str = os.getenv("LOG_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_str, logging.INFO)

    # Ensure logs/ directory exists
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)

    log_filename = logs_dir / f"agent_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    # ── File handler (DEBUG level, full details) ──
    file_handler = logging.FileHandler(log_filename, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    # ── Console handler (INFO level, clean output) ──
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(logging.Formatter("%(message)s"))  # No prefix in terminal

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    # Suppress overly verbose third-party loggers
    for noisy_logger in ["httpx", "httpcore", "urllib3", "git"]:
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)

    return root_logger


# ─────────────────────────────────────────────────────────────
# PORTFOLIO AGENT CLASS
# ─────────────────────────────────────────────────────────────

class PortfolioAgent:
  

    def __init__(self) -> None:
        """Initialize all tools and load configuration."""
        self.logger = logging.getLogger(self.__class__.__name__)

        self.portfolio_path: str = os.getenv("PORTFOLIO_PATH", "../website")

        print(f"\n{Fore.CYAN}  Initializing Portfolio AI Agent...{Style.RESET_ALL}")

        self.memory = MemoryManager()
        self.reader = PortfolioReader()
        self.editor = PortfolioEditor()

        try:
            self.llm = LLMManager()
            self.llm_available = True
        except EnvironmentError as e:
            print(f"\n{Fore.YELLOW}⚠️  AI features disabled: {e}{Style.RESET_ALL}")
            self.llm = None
            self.llm_available = False

        try:
            self.git = GitManager(self.portfolio_path)
            self.git_available = self.git.is_available()
        except Exception:
            self.git = None
            self.git_available = False

        self.portfolio_data: dict = {}
        self.main_html_path: Path | None = None

        self.logger.info("Agent fully initialized")

    # ─────────────────────────────────────────────────────────────
    # UI HELPERS
    # ─────────────────────────────────────────────────────────────

    def _print_banner(self) -> None:
        """Display the welcome banner."""
        banner = f"""
{Fore.CYAN}╔══════════════════════════════════════════════╗
║     🤖  Portfolio AI Agent                   ║
║     Made by Subhan Baig                      ║
╚══════════════════════════════════════════════╝{Style.RESET_ALL}
"""
        print(banner)

    def _print_separator(self, char: str = "─", width: int = 52) -> None:
        print(f"{Fore.CYAN}{char * width}{Style.RESET_ALL}")

    def _section_header(self, title: str, emoji: str = "▸") -> None:
        print(f"\n{Fore.YELLOW}{emoji}  {title.upper()}{Style.RESET_ALL}")
        self._print_separator()

    def _success(self, msg: str) -> None:
        print(f"{Fore.GREEN}  ✅  {msg}{Style.RESET_ALL}")

    def _warn(self, msg: str) -> None:
        print(f"{Fore.YELLOW}  ⚠️   {msg}{Style.RESET_ALL}")

    def _error(self, msg: str) -> None:
        print(f"{Fore.RED}  ❌  {msg}{Style.RESET_ALL}")

    def _info(self, msg: str) -> None:
        print(f"  ℹ️   {msg}")

    def _require_ai(self) -> bool:
      
        if not self.llm_available:
            self._error("Gemini AI is not configured.")
            print("  Add your GEMINI_API_KEY to the .env file and restart.")
            return False
        return True

    def _require_scan(self) -> bool:
      
        if not self.portfolio_data:
            self._warn("Portfolio not yet scanned. Running scan now...")
            return self.run_scan()
        return True

    def _ask(self, prompt: str) -> str:
        try:
            return input(f"{Fore.CYAN}  › {Style.RESET_ALL}{prompt}").strip()
        except (EOFError, KeyboardInterrupt):
            return ""

    def _confirm(self, prompt: str) -> bool:
        answer = self._ask(f"{prompt} [y/N]: ").lower()
        return answer in ("y", "yes")

    def _wrap_print(self, text: str, indent: int = 4, width: int = 80) -> None:
        prefix = " " * indent
        for para in text.split("\n"):
            if para.strip():
                wrapped = textwrap.fill(para, width=width, initial_indent=prefix,
                                        subsequent_indent=prefix)
                print(wrapped)
            else:
                print()

    def _log_action(self, action: str, details: dict) -> None:
        """Save an action to memory."""
        self.memory.add_history(action, details)

    # ─────────────────────────────────────────────────────────────
    # MAIN MENU
    # ─────────────────────────────────────────────────────────────

    def _show_main_menu(self) -> str:
        """Display the main menu and return the user's choice."""
        ai_status = (
            f"{Fore.GREEN}ON{Style.RESET_ALL}"
            if self.llm_available else
            f"{Fore.RED}OFF{Style.RESET_ALL}"
        )
        git_status = (
            f"{Fore.GREEN}ON{Style.RESET_ALL}"
            if self.git_available else
            f"{Fore.YELLOW}N/A{Style.RESET_ALL}"
        )
        scanned = (
            f"{Fore.GREEN}Yes ({len(self.portfolio_data.get('sections', {}))} sections){Style.RESET_ALL}"
            if self.portfolio_data else
            f"{Fore.YELLOW}No{Style.RESET_ALL}"
        )

        print(f"""
{Fore.CYAN}╔══════════════════════════════════════════════╗
║  MAIN MENU                                   ║
╚══════════════════════════════════════════════╝{Style.RESET_ALL}
  Status:  AI {ai_status}  │  Git {git_status}  │  Scanned: {scanned}
{Fore.CYAN}{'─'*48}{Style.RESET_ALL}
  {Fore.WHITE}1{Style.RESET_ALL}  📂  Scan Portfolio
  {Fore.WHITE}2{Style.RESET_ALL}  🔍  Analyze Portfolio          
  {Fore.WHITE}3{Style.RESET_ALL}  ✏️   Edit a Section             
  {Fore.WHITE}4{Style.RESET_ALL}  💡  Generate Suggestions        
  {Fore.WHITE}5{Style.RESET_ALL}  ➕  Add New Project             
  {Fore.WHITE}6{Style.RESET_ALL}  📝  Generate Blog Post          
  {Fore.WHITE}7{Style.RESET_ALL}  🔎  SEO Analysis                
  {Fore.WHITE}8{Style.RESET_ALL}  🔧  Git Operations
  {Fore.WHITE}9{Style.RESET_ALL}  🧠  View Memory
  {Fore.WHITE}10{Style.RESET_ALL} ⚙️   Update Preferences
  {Fore.WHITE}11{Style.RESET_ALL} 🚪  Exit
{Fore.CYAN}{'─'*48}{Style.RESET_ALL}""")
        return self._ask("Choose an option [1-11]: ")

    # ─────────────────────────────────────────────────────────────
    # 1. SCAN
    # ─────────────────────────────────────────────────────────────

    def run_scan(self) -> bool:
        self._section_header("Scanning Portfolio", "📂")

        portfolio_path = self._ask(
            f"Portfolio path [{self.portfolio_path}]: "
        ) or self.portfolio_path

        try:
            files = self.reader.scan_portfolio(portfolio_path)
            self.portfolio_data = self.reader.extract_content(files)

           
            main_html_str = self.portfolio_data.get("main_html_file", "")
            self.main_html_path = Path(main_html_str) if main_html_str else None

           
            self.reader.display_scan_results(self.portfolio_data)

           
            self._log_action("scan", {
                "path": portfolio_path,
                "sections_found": list(self.portfolio_data.get("sections", {}).keys()),
                "file_count": self.portfolio_data.get("file_count", {}),
            })

            self._success(
                f"Portfolio scanned! Found "
                f"{len(self.portfolio_data.get('sections', {}))} sections."
            )
            return True

        except FileNotFoundError as e:
            self._error(str(e))
            return False
        except Exception as e:
            self._error(f"Scan failed: {e}")
            self.logger.exception("Scan error")
            return False

    # ─────────────────────────────────────────────────────────────
    # 2. ANALYZE
    # ─────────────────────────────────────────────────────────────

    def run_analysis(self) -> None:
        """Full AI analysis of the portfolio."""
        self._section_header("AI Portfolio Analysis", "🔍")

        if not self._require_ai(): return
        if not self._require_scan(): return

        print(f"\n  {Fore.CYAN}Sending portfolio to Gemini for analysis...{Style.RESET_ALL}")
        print("  (This may take 10-30 seconds)\n")

        try:
            sections = self.portfolio_data.get("sections", {})
            structure = self.portfolio_data.get("structure", {})

            enriched = dict(sections)
            if structure.get("meta_title"):
                enriched["page_title"] = structure["meta_title"]
            if structure.get("meta_description"):
                enriched["meta_description"] = structure["meta_description"]

            analysis = self.llm.analyze_portfolio(enriched)

            self._print_separator("═")
            print(f"{Fore.YELLOW}  📊  PORTFOLIO ANALYSIS REPORT{Style.RESET_ALL}")
            self._print_separator("═")
            self._wrap_print(analysis, indent=2)
            self._print_separator("═")

            # Save to memory
            self.memory.save_analysis({
                "sections_analyzed": list(sections.keys()),
                "report_preview": analysis[:300],
            })
            self.memory.store_agent_note(
                f"Analysis performed on {len(sections)} sections",
                category="analysis"
            )

            self._log_action("analysis", {
                "sections": list(sections.keys()),
                "report_length": len(analysis),
            })

            if self._confirm("\n  Save analysis report to file?"):
                report_path = Path("logs") / f"analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                report_path.write_text(analysis, encoding="utf-8")
                self._success(f"Report saved to: {report_path}")

        except Exception as e:
            self._error(f"Analysis failed: {e}")
            self.logger.exception("Analysis error")

    # ─────────────────────────────────────────────────────────────
    # 3. EDIT SECTION
    # ─────────────────────────────────────────────────────────────

    def run_edit(self) -> None:
        """AI-assisted editing of a portfolio section."""
        self._section_header("Edit Portfolio Section", "✏️")

        if not self._require_ai(): return
        if not self._require_scan(): return
        if not self.main_html_path:
            self._error("No main HTML file detected. Please scan your portfolio first.")
            return

        sections = self.portfolio_data.get("sections", {})
        if not sections:
            self._warn("No sections found in the scanned portfolio.")
            return

        print(f"\n  Available sections:")
        section_list = list(sections.keys())
        for i, name in enumerate(section_list, 1):
            word_count = len(sections[name].split())
            print(f"    {i:2}. #{name}  ({word_count} words)")

        choice = self._ask("\n  Enter section number or name: ")

        # Resolve section name
        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(section_list):
                section_name = section_list[idx]
            else:
                self._error("Invalid section number.")
                return
        elif choice in sections:
            section_name = choice
        else:
            self._error(f"Section '{choice}' not found.")
            return

        current_content = sections[section_name]

        # Show current content
        print(f"\n{Fore.YELLOW}  CURRENT CONTENT (#{section_name}):{Style.RESET_ALL}")
        self._print_separator()
        self._wrap_print(current_content[:600], indent=2)
        if len(current_content) > 600:
            print(f"  ... [{len(current_content) - 600} more characters]")
        self._print_separator()

        # Ask what to do
        print(f"""
  What would you like to do?
    {Fore.WHITE}1{Style.RESET_ALL}  Let AI improve the existing content
    {Fore.WHITE}2{Style.RESET_ALL}  Write the new content yourself
    {Fore.WHITE}3{Style.RESET_ALL}  Get AI suggestions only (no changes)
    {Fore.WHITE}4{Style.RESET_ALL}  Cancel
""")
        edit_choice = self._ask("Choice [1-4]: ")

        if edit_choice == "4" or not edit_choice:
            print("  Edit cancelled.")
            return

        prefs = self.memory.get_preferences()

        if edit_choice == "1":
            # AI improves existing content
            print(f"\n  {Fore.CYAN}Asking Gemini to improve #{section_name}...{Style.RESET_ALL}")
            try:
                improved = self.llm.improve_text(
                    current_content,
                    context=f"portfolio #{section_name} section",
                    style=prefs.get("writing_style", "professional"),
                )
                new_content = improved
            except Exception as e:
                self._error(f"AI improvement failed: {e}")
                return

        elif edit_choice == "2":
            # Manual input
            print(f"\n  Enter new content for #{section_name}.")
            print("  (Type your text, then press Enter twice to finish)")
            lines = []
            try:
                while True:
                    line = input()
                    if line == "" and lines and lines[-1] == "":
                        break
                    lines.append(line)
            except (EOFError, KeyboardInterrupt):
                pass
            new_content = "\n".join(lines).strip()
            if not new_content:
                print("  No content entered. Edit cancelled.")
                return

        elif edit_choice == "3":
            # Suggestions only
            print(f"\n  {Fore.CYAN}Generating suggestions for #{section_name}...{Style.RESET_ALL}\n")
            try:
                suggestions = self.llm.suggest_improvements(
                    section_name, current_content, prefs
                )
                self._print_separator("═")
                self._wrap_print(suggestions, indent=2)
                self._print_separator("═")
                self.memory.save_recommendation(section_name, suggestions)
                self._success("Suggestions saved to memory.")
            except Exception as e:
                self._error(f"Could not generate suggestions: {e}")
            return
        else:
            print("  Invalid choice. Edit cancelled.")
            return

        # Preview the change
        print(f"\n{Fore.YELLOW}  📋 PREVIEW:{Style.RESET_ALL}")
        preview = self.editor.preview_change(
            self.main_html_path, section_name, new_content
        )
        print(preview)

        # Confirm before writing
        if not self._confirm("  Apply this change?"):
            print("  Change discarded.")
            return

        # Backup first
        print(f"  Creating backup...")
        backup_dir = self.editor.backup_files(self.main_html_path)
        self._success(f"Backup saved: {backup_dir}")

        # Apply the change
        success, msg = self.editor.update_section(
            self.main_html_path, section_name, new_content
        )

        if success:
            self._success(f"Section #{section_name} updated!")
            self._log_action("edit_section", {
                "section": section_name,
                "method": ["ai_improve", "manual", "suggestions"][int(edit_choice) - 1],
                "backup": str(backup_dir),
            })
            self.memory.store_agent_note(
                f"Edited #{section_name} section",
                category="edit"
            )

            # Git commit prompt
            if self.git_available and self._confirm("\n  Commit this change to Git?"):
                commit_msg = self.git.generate_commit_message(
                    f"update {section_name} section"
                )
                commit_msg = self._ask(f"  Commit message [{commit_msg}]: ") or commit_msg

                ok, result = self.git.add_changes([str(self.main_html_path)])
                if ok:
                    ok, result = self.git.commit_changes(commit_msg)
                    if ok:
                        self._success(result)
                    else:
                        self._warn(f"Commit failed: {result}")
                else:
                    self._warn(f"Staging failed: {result}")
        else:
            self._error(f"Update failed: {msg}")
            if self._confirm("  Restore from backup?"):
                if self.editor.restore_backup(backup_dir, self.main_html_path):
                    self._success("File restored from backup.")

    # ─────────────────────────────────────────────────────────────
    # 4. SUGGESTIONS
    # ─────────────────────────────────────────────────────────────

    def run_suggestions(self) -> None:
        """Generate AI improvement suggestions for the portfolio."""
        self._section_header("AI Suggestions", "💡")

        if not self._require_ai(): return
        if not self._require_scan(): return

        sections = self.portfolio_data.get("sections", {})
        section_list = list(sections.keys())

        print(f"\n  Analyze which section?")
        for i, name in enumerate(section_list, 1):
            print(f"    {i:2}. #{name}")
        print(f"     0. All sections (comprehensive report)")

        choice = self._ask("\n  Choice: ")

        prefs = self.memory.get_preferences()

        if choice == "0":
            # All sections
            print(f"\n  {Fore.CYAN}Generating comprehensive suggestions...{Style.RESET_ALL}\n")
            target_sections = section_list
        elif choice.isdigit() and 0 < int(choice) <= len(section_list):
            target_sections = [section_list[int(choice) - 1]]
        else:
            self._error("Invalid choice.")
            return

        for section_name in target_sections:
            content = sections[section_name]
            print(f"\n{Fore.YELLOW}  ── #{section_name} ──{Style.RESET_ALL}")

            try:
                suggestions = self.llm.suggest_improvements(section_name, content, prefs)
                self._wrap_print(suggestions, indent=2)
                self.memory.save_recommendation(section_name, suggestions)
                self.memory.store_agent_note(
                    f"Generated suggestions for #{section_name}",
                    category="suggestion"
                )
            except Exception as e:
                self._error(f"Could not generate suggestions for #{section_name}: {e}")

        self._log_action("suggestions", {"sections": target_sections})
        self._success("Suggestions saved to memory.")

    # ─────────────────────────────────────────────────────────────
    # 5. ADD PROJECT
    # ─────────────────────────────────────────────────────────────

    def run_add_project(self) -> None:
        """Collect project details and add a new project card to the portfolio."""
        self._section_header("Add New Project", "➕")

        if not self._require_scan(): return

        print("\n  Let's collect info about your new project.\n")

        name = self._ask("  Project name: ")
        if not name:
            print("  Cancelled.")
            return

        print("  Technologies used (comma-separated, e.g. Python, FastAPI, PostgreSQL):")
        tech_input = self._ask("  › ")
        tech_stack = [t.strip() for t in tech_input.split(",") if t.strip()]

        print("  Key features (comma-separated):")
        features_input = self._ask("  › ")
        features = [f.strip() for f in features_input.split(",") if f.strip()]

        github_url = self._ask("  GitHub URL (optional, press Enter to skip): ")
        live_url = self._ask("  Live demo URL (optional, press Enter to skip): ")
        image_url = self._ask("  Screenshot URL (optional, press Enter to skip): ")
        extra_context = self._ask("  Any extra context for the AI? (optional): ")

        # Generate description with AI or manually
        if self.llm_available:
            print(f"\n  {Fore.CYAN}Generating project description with Gemini...{Style.RESET_ALL}")
            try:
                prefs = self.memory.get_preferences()
                description = self.llm.generate_project_description(
                    project_name=name,
                    tech_stack=tech_stack,
                    features=features,
                    context=extra_context,
                    style=prefs.get("writing_style", "professional"),
                )
                print(f"\n  {Fore.YELLOW}Generated description:{Style.RESET_ALL}")
                self._wrap_print(description, indent=2)

                if not self._confirm("\n  Use this description?"):
                    description = self._ask("  Enter your own description: ")
            except Exception as e:
                self._error(f"AI description failed: {e}")
                description = self._ask("  Enter description manually: ")
        else:
            description = self._ask("  Project description: ")

        if not description:
            self._warn("No description provided. Cancelled.")
            return

        # Generate the HTML card
        card_html = self.editor.generate_project_card_html(
            name=name,
            description=description,
            tech_stack=tech_stack,
            github_url=github_url,
            live_url=live_url,
            image_url=image_url,
        )

        print(f"\n{Fore.YELLOW}  Generated HTML Card:{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{card_html}{Style.RESET_ALL}")

        if not self._confirm("\n  Add this card to your portfolio?"):
            print("  Cancelled.")
            return

        if not self.main_html_path:
            self._error("No main HTML file found. Cannot add project.")
            return

        # Find the projects section ID
        sections = self.portfolio_data.get("sections", {})
        proj_section = next(
            (k for k in sections if "project" in k.lower() or "portfolio" in k.lower()),
            None
        )

        if not proj_section:
            proj_section = self._ask(
                "  Enter the section ID where projects live (e.g. 'projects'): "
            )
        else:
            proj_section = self._ask(
                f"  Projects section ID [{proj_section}]: "
            ) or proj_section

        # Backup
        backup_dir = self.editor.backup_files(self.main_html_path)
        self._success(f"Backup: {backup_dir}")

        # Add to portfolio
        success, msg = self.editor.add_project(self.main_html_path, proj_section, card_html)

        if success:
            self._success("Project added to portfolio!")
            self.memory.add_project({
                "name": name,
                "tech_stack": tech_stack,
                "features": features,
                "github_url": github_url,
                "live_url": live_url,
            })
            self._log_action("add_project", {"project_name": name, "backup": str(backup_dir)})
        else:
            self._error(f"Failed to add project: {msg}")
            if self._confirm("  Restore from backup?"):
                self.editor.restore_backup(backup_dir, self.main_html_path)

    # ─────────────────────────────────────────────────────────────
    # 6. BLOG POST
    # ─────────────────────────────────────────────────────────────

    def run_blog_generator(self) -> None:
        """Generate a complete blog post with Gemini."""
        self._section_header("Blog Post Generator", "📝")

        if not self._require_ai(): return

        topic = self._ask("  Blog post topic: ")
        if not topic:
            print("  Cancelled.")
            return

        print(f"""
  Writing style:
    {Fore.WHITE}1{Style.RESET_ALL}  Technical (deep dive, for developers)
    {Fore.WHITE}2{Style.RESET_ALL}  Tutorial  (step-by-step how-to)
    {Fore.WHITE}3{Style.RESET_ALL}  Opinion   (thought leadership)
    {Fore.WHITE}4{Style.RESET_ALL}  Casual    (approachable, storytelling)
""")
        style_map = {"1": "technical", "2": "tutorial", "3": "opinion", "4": "casual"}
        style = style_map.get(self._ask("  Style [1-4]: "), "technical")

        print(f"""
  Post length:
    {Fore.WHITE}1{Style.RESET_ALL}  Short  (~600 words)
    {Fore.WHITE}2{Style.RESET_ALL}  Medium (~1000 words)
    {Fore.WHITE}3{Style.RESET_ALL}  Long   (~1800 words)
""")
        length_map = {"1": "short", "2": "medium", "3": "long"}
        length = length_map.get(self._ask("  Length [1-3]: "), "medium")

        print(f"\n  {Fore.CYAN}Writing your blog post...{Style.RESET_ALL}")

        try:
            content = self.llm.generate_blog_content(topic, style, length)

            print(f"\n{Fore.YELLOW}  📄 GENERATED BLOG POST{Style.RESET_ALL}")
            self._print_separator("═")
            self._wrap_print(content, indent=2)
            self._print_separator("═")

            # Save to file
            if self._confirm("\n  Save to file?"):
                safe_topic = "".join(c if c.isalnum() or c in "-_ " else "" for c in topic)
                safe_topic = safe_topic.replace(" ", "_")[:40]
                filename = Path("logs") / f"blog_{safe_topic}_{datetime.now().strftime('%Y%m%d')}.md"
                filename.write_text(content, encoding="utf-8")
                self._success(f"Saved to: {filename}")

            self._log_action("blog_generated", {"topic": topic, "style": style, "length": length})

        except Exception as e:
            self._error(f"Blog generation failed: {e}")

    # ─────────────────────────────────────────────────────────────
    # 7. SEO ANALYSIS
    # ─────────────────────────────────────────────────────────────

    def run_seo_analysis(self) -> None:
        """Run an AI-powered SEO audit on the portfolio."""
        self._section_header("SEO Analysis", "🔎")

        if not self._require_ai(): return
        if not self._require_scan(): return

        print(f"\n  {Fore.CYAN}Running SEO analysis with Gemini...{Style.RESET_ALL}\n")

        try:
            sections = self.portfolio_data.get("sections", {})
            structure = self.portfolio_data.get("structure", {})

            # Combine sections with meta info
            seo_content = dict(sections)
            seo_content["meta_title"] = structure.get("meta_title", "")
            seo_content["meta_description"] = structure.get("meta_description", "")
            seo_content["nav_links"] = str(structure.get("nav_links", []))

            suggestions = self.llm.generate_seo_suggestions(seo_content)

            self._print_separator("═")
            print(f"{Fore.YELLOW}  🔎  SEO ANALYSIS REPORT{Style.RESET_ALL}")
            self._print_separator("═")
            self._wrap_print(suggestions, indent=2)
            self._print_separator("═")

            # Save
            if self._confirm("\n  Save SEO report to file?"):
                report_path = (
                    Path("logs") / f"seo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                )
                report_path.write_text(suggestions, encoding="utf-8")
                self._success(f"SEO report saved: {report_path}")

            self.memory.store_agent_note("SEO analysis performed", category="seo")
            self._log_action("seo_analysis", {})

        except Exception as e:
            self._error(f"SEO analysis failed: {e}")

    # ─────────────────────────────────────────────────────────────
    # 8. GIT OPERATIONS
    # ─────────────────────────────────────────────────────────────

    def run_git_operations(self) -> None:
        """Interactive Git operations menu."""
        self._section_header("Git Operations", "🔧")

        if not self.git_available:
            self._warn("Git is not available for this portfolio.")
            print(f"\n  Possible reasons:")
            print(f"    • The portfolio folder is not a Git repo (run `git init` there)")
            print(f"    • GitPython is not installed (run `pip install gitpython`)")
            return

        while True:
            status = self.git.check_status()
            self.git.display_status(status)

            print(f"""  Git Actions:
    {Fore.WHITE}1{Style.RESET_ALL}  Stage all changes     (git add .)
    {Fore.WHITE}2{Style.RESET_ALL}  Commit staged changes
    {Fore.WHITE}3{Style.RESET_ALL}  Create new branch
    {Fore.WHITE}4{Style.RESET_ALL}  Push to remote        ⚠️  (manual confirm required)
    {Fore.WHITE}5{Style.RESET_ALL}  View recent commits
    {Fore.WHITE}6{Style.RESET_ALL}  View available branches
    {Fore.WHITE}7{Style.RESET_ALL}  Back to main menu
""")
            choice = self._ask("  Choice [1-7]: ")

            if choice == "1":
                ok, msg = self.git.add_changes()
                (self._success if ok else self._error)(msg)

            elif choice == "2":
                default_msg = self.git.generate_commit_message("portfolio updates")
                commit_msg = self._ask(f"  Commit message [{default_msg}]: ") or default_msg
                ok, result = self.git.commit_changes(commit_msg)
                (self._success if ok else self._error)(result)
                if ok:
                    self._log_action("git_commit", {"message": commit_msg})

            elif choice == "3":
                branch_name = self._ask("  New branch name: ")
                if branch_name:
                    ok, msg = self.git.create_branch(branch_name)
                    (self._success if ok else self._error)(msg)

            elif choice == "4":
                self._warn("PUSH will upload changes to your remote repository!")
                if self._confirm("  Are you sure you want to push?"):
                    remote = self._ask("  Remote name [origin]: ") or "origin"
                    ok, msg = self.git.push_changes(remote)
                    (self._success if ok else self._error)(msg)
                    if ok:
                        self._log_action("git_push", {"remote": remote})
                else:
                    print("  Push cancelled.")

            elif choice == "5":
                commits = self.git.get_recent_commits(10)
                print(f"\n{Fore.YELLOW}  Recent Commits:{Style.RESET_ALL}")
                for c in commits:
                    print(
                        f"  [{Fore.CYAN}{c['hash']}{Style.RESET_ALL}] "
                        f"{c['date']}  {c['message'][:55]}  "
                        f"({c['author']})"
                    )

            elif choice == "6":
                branches = self.git.list_branches()
                current = status.get("current_branch", "")
                print(f"\n{Fore.YELLOW}  Branches:{Style.RESET_ALL}")
                for b in branches:
                    marker = f" {Fore.GREEN}← current{Style.RESET_ALL}" if b == current else ""
                    print(f"    • {b}{marker}")

            elif choice == "7":
                break
            else:
                self._warn("Invalid choice.")

    # ─────────────────────────────────────────────────────────────
    # 9. MEMORY
    # ─────────────────────────────────────────────────────────────

    def run_view_memory(self) -> None:
        """Display the memory summary."""
        self._section_header("Agent Memory", "🧠")
        self.memory.display_summary()

        if self._confirm("  View full memory JSON?"):
            import json
            print(f"\n{Fore.CYAN}")
            print(json.dumps(self.memory.memory, indent=2, ensure_ascii=False)[:4000])
            print(f"{Style.RESET_ALL}")
            if len(str(self.memory.memory)) > 4000:
                print("  [... memory truncated. View memory/memory.json for full content]")

    # ─────────────────────────────────────────────────────────────
    # 10. PREFERENCES
    # ─────────────────────────────────────────────────────────────

    def run_update_preferences(self) -> None:
        """Interactive preferences editor."""
        self._section_header("Update Preferences", "⚙️")

        prefs = self.memory.get_preferences()

        print(f"\n  Current preferences:")
        for k, v in prefs.items():
            print(f"    {Fore.YELLOW}{k}{Style.RESET_ALL}: {v}")

        print(f"""
  Update which preference?
    {Fore.WHITE}1{Style.RESET_ALL}  Writing style      ({prefs.get('writing_style', 'professional')})
    {Fore.WHITE}2{Style.RESET_ALL}  Description length  ({prefs.get('description_length', 'short')})
    {Fore.WHITE}3{Style.RESET_ALL}  Theme               ({prefs.get('theme', 'dark')})
    {Fore.WHITE}4{Style.RESET_ALL}  Auto backup         ({prefs.get('auto_backup', True)})
    {Fore.WHITE}5{Style.RESET_ALL}  Language            ({prefs.get('language', 'english')})
    {Fore.WHITE}6{Style.RESET_ALL}  Back
""")
        choice = self._ask("  Choice [1-6]: ")

        updates = {
            "1": ("writing_style", ["professional", "casual", "technical", "creative"],
                  "Writing style"),
            "2": ("description_length", ["short", "medium", "long"], "Description length"),
            "3": ("theme", ["dark", "light", "cyberpunk", "minimal"], "Theme"),
            "4": ("auto_backup", ["true", "false"], "Auto backup (true/false)"),
            "5": ("language", ["english", "urdu", "bilingual"], "Language"),
        }

        if choice in updates:
            key, options, label = updates[choice]
            opts_str = " / ".join(options)
            value = self._ask(f"  {label} [{opts_str}]: ")

            if value in options or (choice == "4" and value in ("true", "false")):
                # Convert "true"/"false" string to bool for auto_backup
                if choice == "4":
                    value = value == "true"

                self.memory.update_memory(f"user_preferences.{key}", value)
                self._success(f"{label} → {value}")
                self._log_action("update_preferences", {key: value})
            else:
                self._warn(f"Invalid value. Choose from: {opts_str}")
        elif choice != "6":
            self._warn("Invalid choice.")

    # ─────────────────────────────────────────────────────────────
    # MAIN LOOP
    # ─────────────────────────────────────────────────────────────

    def run(self) -> None:
        """Start the main interactive agent loop."""
        self._print_banner()

        # Show memory greeting
        prefs = self.memory.get_preferences()
        recent = self.memory.get_previous_actions(1)

        if recent:
            last_ts = recent[0].get("timestamp", "")[:10]
            last_action = recent[0].get("action", "")
            print(f"  {Fore.CYAN}Welcome back!{Style.RESET_ALL} "
                  f"Last action: {last_action} on {last_ts}")
        else:
            print(f"  {Fore.CYAN}Welcome!{Style.RESET_ALL} "
                  "First run detected. Let's get started!")

        print(f"  Portfolio path: {Fore.YELLOW}{self.portfolio_path}{Style.RESET_ALL}")
        print(f"  AI Gemini    : {Fore.GREEN if self.llm_available else Fore.RED}"
              f"{'Available ✅' if self.llm_available else 'Not configured ❌'}"
              f"{Style.RESET_ALL}")

        menu_actions = {
            "1":  self.run_scan,
            "2":  self.run_analysis,
            "3":  self.run_edit,
            "4":  self.run_suggestions,
            "5":  self.run_add_project,
            "6":  self.run_blog_generator,
            "7":  self.run_seo_analysis,
            "8":  self.run_git_operations,
            "9":  self.run_view_memory,
            "10": self.run_update_preferences,
        }

        while True:
            choice = self._show_main_menu()

            if choice == "11" or choice.lower() in ("exit", "quit", "q"):
                print(f"\n  {Fore.CYAN}Goodbye! Your portfolio is in good hands. 🚀{Style.RESET_ALL}\n")
                break

            action = menu_actions.get(choice)
            if action:
                try:
                    action()
                except KeyboardInterrupt:
                    print(f"\n{Fore.YELLOW}  Action cancelled by user.{Style.RESET_ALL}")
                except Exception as e:
                    self._error(f"Unexpected error: {e}")
                    self.logger.exception("Unhandled error in agent loop")
            else:
                self._warn("Invalid option. Please choose 1-11.")

            # Pause before redisplaying menu
            input(f"\n  {Fore.CYAN}Press Enter to continue...{Style.RESET_ALL}")


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def main() -> None:
    """Application entry point."""
    setup_logging()
    logger = logging.getLogger("main")

    try:
        agent = PortfolioAgent()
        agent.run()
    except KeyboardInterrupt:
        print("\n\n  Interrupted. Goodbye!")
        sys.exit(0)
    except EnvironmentError as e:
        # Usually a missing API key or wrong path
        print(f"\n❌ Configuration error:\n{e}\n")
        sys.exit(1)
    except Exception as e:
        logger.exception("Fatal error")
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()