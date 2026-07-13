"""
tools/portfolio_reader.py
==========================
Portfolio Reader - Scans your portfolio directory and extracts structured content.

This module is responsible for READING your portfolio files. It:
  1. Scans the portfolio directory for HTML, CSS, and JS files
  2. Parses HTML with BeautifulSoup to extract section content
  3. Builds a structured Python dict of what it found
  4. Detects the portfolio's structure (sections, nav links, etc.)
  5. Extracts text and metadata for AI analysis

It NEVER writes or modifies any files — that's the editor's job.

Author: Portfolio AI Agent
"""

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# KNOWN SECTION IDENTIFIERS
# The reader looks for these IDs / classes in your HTML.
# Add your own if your portfolio uses different naming.
# ─────────────────────────────────────────────────────────────
SECTION_IDS = [
    "hero", "home", "banner",
    "about", "about-me", "aboutme",
    "skills", "tech-stack", "technologies",
    "experience", "timeline", "work-experience",
    "projects", "portfolio", "work", "case-studies",
    "certifications", "certs", "achievements",
    "services",
    "blog", "articles", "posts",
    "contact", "contact-me", "contactme",
    "resume", "cv",
    "education",
    "testimonials", "reviews",
]

# HTML5 semantic tags to look for as fallback
SEMANTIC_TAGS = ["section", "article", "main", "aside"]

# Maximum characters to extract per section (to avoid huge dicts)
MAX_SECTION_CHARS = 3000


class PortfolioReader:
    """
    Scans and reads a portfolio website's source files.

    Usage:
        reader = PortfolioReader()
        files  = reader.scan_portfolio("/path/to/portfolio")
        data   = reader.extract_content(files)
    """

    def __init__(self) -> None:
        """Initialize the Portfolio Reader."""
        logger.info("✅ Portfolio Reader ready")

    # ─────────────────────────────────────────────────────────────
    # PUBLIC METHODS
    # ─────────────────────────────────────────────────────────────

    def scan_portfolio(self, portfolio_path: str) -> Dict[str, List[Path]]:
        """Scan the portfolio directory and categorize all relevant files.

        Args:
            portfolio_path: Absolute or relative path to the portfolio folder.

        Returns:
            Dictionary with keys "html", "css", "js" each containing a list
            of Path objects for discovered files.

        Raises:
            FileNotFoundError: If the portfolio_path does not exist.
        """
        path = Path(portfolio_path).resolve()

        if not path.exists():
            raise FileNotFoundError(
                f"❌ Portfolio path not found: {path}\n"
                f"   Check PORTFOLIO_PATH in your .env file."
            )

        logger.info(f"📂 Scanning portfolio at: {path}")

        files: Dict[str, List[Path]] = {"html": [], "css": [], "js": []}

        # Walk every file in the directory tree
        for item in path.rglob("*"):
            if item.is_file():
                ext = item.suffix.lower()
                # Skip hidden directories and common non-source dirs
                if any(part.startswith(".") for part in item.parts):
                    continue
                if any(skip in item.parts for skip in ["node_modules", "__pycache__", "vendor"]):
                    continue

                if ext == ".html":
                    files["html"].append(item)
                elif ext == ".css":
                    files["css"].append(item)
                elif ext == ".js":
                    files["js"].append(item)

        logger.info(
            f"   Found: {len(files['html'])} HTML, "
            f"{len(files['css'])} CSS, "
            f"{len(files['js'])} JS files"
        )

        return files

    def read_files(self, file_paths: List[Path]) -> Dict[str, str]:
        """Read and return the raw text content of a list of files.

        Args:
            file_paths: List of Path objects to read.

        Returns:
            Dict mapping filename → raw file content.
        """
        contents: Dict[str, str] = {}

        for fpath in file_paths:
            try:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    contents[fpath.name] = f.read()
                logger.debug(f"   Read: {fpath.name}")
            except Exception as e:
                logger.warning(f"   ⚠️  Could not read {fpath.name}: {e}")

        return contents

    def detect_structure(self, html_content: str) -> Dict[str, Any]:
        """Detect the high-level structure of the portfolio from its HTML.

        Looks for: navigation links, section IDs, meta tags, heading tags,
        social links, and the overall layout approach.

        Args:
            html_content: Raw HTML string (typically from index.html).

        Returns:
            Structured dict describing the portfolio's architecture.
        """
        soup = BeautifulSoup(html_content, "lxml")
        structure: Dict[str, Any] = {
            "sections_found": [],
            "nav_links": [],
            "meta_title": "",
            "meta_description": "",
            "h1_tags": [],
            "social_links": [],
            "has_dark_mode": False,
            "has_animations": False,
            "has_contact_form": False,
            "script_count": 0,
            "style_sheets": [],
        }

        # ── Page meta ──
        title_tag = soup.find("title")
        structure["meta_title"] = title_tag.get_text(strip=True) if title_tag else ""

        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            structure["meta_description"] = meta_desc.get("content", "")

        # ── Navigation links ──
        nav = soup.find("nav")
        if nav:
            structure["nav_links"] = [
                {"text": a.get_text(strip=True), "href": a.get("href", "")}
                for a in nav.find_all("a")
                if a.get_text(strip=True)
            ]

        # ── Sections ──
        found_sections: List[str] = []

        # Method 1: Look for known IDs
        for section_id in SECTION_IDS:
            elem = soup.find(id=section_id)
            if elem:
                found_sections.append(section_id)

        # Method 2: Look for semantic <section> tags with ID attributes
        for sec in soup.find_all("section"):
            sec_id = sec.get("id") or sec.get("class", [""])[0]
            if sec_id and sec_id not in found_sections:
                found_sections.append(str(sec_id))

        structure["sections_found"] = found_sections

        # ── H1 headings ──
        structure["h1_tags"] = [h.get_text(strip=True) for h in soup.find_all("h1")]

        # ── Social links ──
        social_keywords = ["github", "linkedin", "twitter", "x.com", "instagram", "youtube"]
        for a in soup.find_all("a", href=True):
            href = a.get("href", "").lower()
            if any(kw in href for kw in social_keywords):
                structure["social_links"].append(
                    {"platform": next((k for k in social_keywords if k in href), "other"),
                     "url": a["href"]}
                )

        # ── Feature detection ──
        page_text = html_content.lower()
        structure["has_dark_mode"] = (
            "dark-mode" in page_text or "theme-toggle" in page_text or
            'data-theme' in page_text
        )
        structure["has_animations"] = (
            "animate" in page_text or "intersection" in page_text or
            "gsap" in page_text or "aos" in page_text
        )
        structure["has_contact_form"] = bool(soup.find("form"))

        # ── External resources ──
        structure["script_count"] = len(soup.find_all("script"))
        structure["style_sheets"] = [
            link["href"]
            for link in soup.find_all("link", rel="stylesheet")
            if link.get("href")
        ]

        logger.info(f"   Structure detected: {len(found_sections)} sections")
        return structure

    def extract_content(self, files: Dict[str, List[Path]]) -> Dict[str, Any]:
        """Extract all meaningful content from the portfolio files.

        This is the main method — it ties everything together:
        1. Reads the HTML files
        2. Parses them with BeautifulSoup
        3. Extracts per-section text
        4. Detects the overall structure
        5. Returns a unified content dictionary

        Args:
            files: Dict from scan_portfolio() with "html", "css", "js" keys.

        Returns:
            A rich dict with all portfolio content, ready for AI analysis.
        """
        result: Dict[str, Any] = {
            "sections": {},       # Section name → extracted text
            "structure": {},      # Page structure metadata
            "raw_html": {},       # Filename → raw HTML (for the editor to use)
            "css_summary": "",    # Brief CSS info
            "js_summary": "",     # Brief JS info
            "file_count": {
                "html": len(files["html"]),
                "css": len(files["css"]),
                "js": len(files["js"]),
            },
            "main_html_file": "", # Path to the detected main HTML file
        }

        # ── Find main HTML file ──
        main_html: Optional[Path] = self._find_main_html(files["html"])
        if not main_html:
            logger.warning("⚠️  No main HTML file found. Check your portfolio path.")
            return result

        result["main_html_file"] = str(main_html)
        logger.info(f"   Main HTML file: {main_html.name}")

        # ── Read all HTML files ──
        html_contents = self.read_files(files["html"])
        result["raw_html"] = {str(p): c for p, c in zip(files["html"], html_contents.values())}

        # ── Parse main HTML ──
        main_content = html_contents.get(main_html.name, "")
        if not main_content:
            logger.error("Could not read main HTML file content.")
            return result

        # ── Detect structure from main HTML ──
        result["structure"] = self.detect_structure(main_content)

        # ── Extract section content ──
        result["sections"] = self._extract_sections(main_content)

        # ── Summarize CSS and enrich structure flags ──
        if files["css"]:
            css_contents = self.read_files(files["css"])
            result["css_summary"] = self._summarize_css(css_contents)
            combined_css = " ".join(css_contents.values()).lower()
            if "dark-mode" in combined_css or "data-theme" in combined_css:
                result["structure"]["has_dark_mode"] = True
            if "keyframes" in combined_css or "transition" in combined_css or "animation" in combined_css:
                result["structure"]["has_animations"] = True

        # ── Summarize JS and enrich structure flags ──
        if files["js"]:
            js_contents = self.read_files(files["js"])
            result["js_summary"] = self._summarize_js(js_contents)
            combined_js = " ".join(js_contents.values()).lower()
            if "intersectionobserver" in combined_js or "animate" in combined_js or "gsap" in combined_js or "aos" in combined_js:
                result["structure"]["has_animations"] = True
            if "localstorage" in combined_js and ("theme" in combined_js or "dark" in combined_js):
                result["structure"]["has_dark_mode"] = True

        logger.info(
            f"✅ Content extraction complete: "
            f"{len(result['sections'])} sections extracted"
        )
        return result

    # ─────────────────────────────────────────────────────────────
    # PRIVATE HELPERS
    # ─────────────────────────────────────────────────────────────

    def _find_main_html(self, html_files: List[Path]) -> Optional[Path]:
        """Determine which HTML file is the main portfolio page.

        Prefers index.html, then looks for the file with the most content.

        Args:
            html_files: List of discovered HTML Path objects.

        Returns:
            The Path of the main HTML file, or None if no files exist.
        """
        if not html_files:
            return None

        # Prefer files named index.html (case-insensitive)
        for f in html_files:
            if f.name.lower() == "index.html":
                return f

        # Fallback: return the largest file (likely the main page)
        try:
            return max(html_files, key=lambda f: f.stat().st_size)
        except Exception:
            return html_files[0]

    def _extract_sections(self, html_content: str) -> Dict[str, str]:
        """Extract plain text from each detected section of the HTML.

        Args:
            html_content: Raw HTML string.

        Returns:
            Dict mapping section name → cleaned text content.
        """
        soup = BeautifulSoup(html_content, "lxml")
        sections: Dict[str, str] = {}

        # ── Strategy 1: Find by known IDs ──
        for section_id in SECTION_IDS:
            element = soup.find(id=section_id)
            if element:
                text = self._clean_text(element)
                if text:
                    sections[section_id] = text[:MAX_SECTION_CHARS]

        # ── Strategy 2: Find <section> tags not yet captured ──
        for sec_elem in soup.find_all("section"):
            sec_id = str(sec_elem.get("id", ""))
            sec_class = " ".join(sec_elem.get("class", []))
            key = sec_id or sec_class or f"section_{len(sections)}"

            if key not in sections:
                text = self._clean_text(sec_elem)
                if len(text) > 50:  # Skip nearly empty sections
                    sections[key] = text[:MAX_SECTION_CHARS]

        # ── Strategy 3: Extract nav content if not already found ──
        if "nav" not in sections:
            nav = soup.find("nav")
            if nav:
                sections["navigation"] = self._clean_text(nav)[:500]

        # ── Strategy 4: Whole-page fallback if nothing found ──
        if not sections:
            logger.warning("No sections found via ID search — using full page text")
            body = soup.find("body")
            if body:
                sections["full_page"] = self._clean_text(body)[:MAX_SECTION_CHARS]

        logger.info(f"   Sections extracted: {list(sections.keys())}")
        return sections

    def _clean_text(self, element: Tag) -> str:
        """Extract clean, readable text from a BeautifulSoup element.

        Removes script/style tags, collapses whitespace.

        Args:
            element: A BeautifulSoup Tag object.

        Returns:
            Clean text string.
        """
        # Remove script and style tags from the element copy
        for tag in element.find_all(["script", "style", "noscript"]):
            tag.decompose()

        # Get text with space separator, then clean up whitespace
        text = element.get_text(separator=" ", strip=True)

        # Collapse multiple spaces and newlines
        import re
        text = re.sub(r"\s+", " ", text).strip()

        return text

    def _summarize_css(self, css_contents: Dict[str, str]) -> str:
        """Create a brief summary of the CSS files (themes, variables, etc.).

        Args:
            css_contents: Dict of filename → CSS content.

        Returns:
            Short summary string describing the CSS setup.
        """
        summary_parts: List[str] = []

        for filename, content in css_contents.items():
            # Look for CSS custom properties (design tokens)
            import re
            variables = re.findall(r"--([\w-]+)\s*:\s*([^;]+);", content)

            summary_parts.append(
                f"File: {filename} ({len(content):,} chars)"
            )
            if variables:
                var_preview = ", ".join(f"--{k}" for k, _ in variables[:8])
                summary_parts.append(f"  CSS Variables: {var_preview}")

            # Detect frameworks/conventions
            if "@keyframes" in content:
                summary_parts.append("  ✅ Has CSS animations")
            if "@media" in content:
                summary_parts.append("  ✅ Has responsive design (media queries)")
            if "glassmorphism" in content.lower() or "backdrop-filter" in content:
                summary_parts.append("  ✅ Uses glassmorphism effects")

        return "\n".join(summary_parts)

    def _summarize_js(self, js_contents: Dict[str, str]) -> str:
        """Create a brief summary of the JavaScript files.

        Args:
            js_contents: Dict of filename → JS content.

        Returns:
            Short summary string.
        """
        summary_parts: List[str] = []

        for filename, content in js_contents.items():
            summary_parts.append(f"File: {filename} ({len(content):,} chars)")

            # Detect common JS patterns
            if "IntersectionObserver" in content:
                summary_parts.append("  ✅ Scroll animations (IntersectionObserver)")
            if "localStorage" in content:
                summary_parts.append("  ✅ Uses localStorage (e.g. theme toggle)")
            if "fetch(" in content or "axios" in content:
                summary_parts.append("  ✅ Makes API calls")
            if "addEventListener" in content:
                summary_parts.append("  ✅ Has event listeners")

        return "\n".join(summary_parts)

    def get_section_html(self, html_file: Path, section_id: str) -> Optional[str]:
        """Return the raw HTML of a specific section element.

        Useful for the editor — it needs the HTML, not just the text.

        Args:
            html_file:  Path to the HTML file.
            section_id: The ID attribute to look for (e.g. "about").

        Returns:
            Raw HTML string of the section, or None if not found.
        """
        try:
            with open(html_file, "r", encoding="utf-8", errors="replace") as f:
                html_content = f.read()
        except Exception as e:
            logger.error(f"Could not read {html_file}: {e}")
            return None

        soup = BeautifulSoup(html_content, "lxml")
        element = soup.find(id=section_id)

        if element:
            return str(element)
        return None

    def display_scan_results(self, scan_result: Dict[str, Any]) -> None:
        """Pretty-print a summary of the scan/extraction results.

        Args:
            scan_result: The dict returned by extract_content().
        """
        from colorama import Fore, Style

        structure = scan_result.get("structure", {})
        sections = scan_result.get("sections", {})

        print(f"\n{Fore.CYAN}{'═'*52}")
        print("  📂  PORTFOLIO SCAN RESULTS")
        print(f"{'═'*52}{Style.RESET_ALL}")

        main_file = scan_result.get("main_html_file", "unknown")
        print(f"  Main file  : {Path(main_file).name if main_file else 'Not found'}")
        fc = scan_result.get("file_count", {})
        print(f"  Files found: {fc.get('html',0)} HTML, {fc.get('css',0)} CSS, {fc.get('js',0)} JS")

        print(f"\n{Fore.YELLOW}  📋 META:{Style.RESET_ALL}")
        print(f"     Title      : {structure.get('meta_title', '(none)')}")
        print(f"     Description: {structure.get('meta_description', '(none)')[:70] or '(none)'}")

        print(f"\n{Fore.YELLOW}  🗂  SECTIONS DETECTED ({len(sections)}):{Style.RESET_ALL}")
        for sec, content in sections.items():
            word_count = len(content.split())
            print(f"     ✅ #{sec:<20} ({word_count} words)")

        if structure.get("social_links"):
            print(f"\n{Fore.YELLOW}  🔗 SOCIAL LINKS:{Style.RESET_ALL}")
            for sl in structure["social_links"]:
                print(f"     • {sl['platform']}: {sl['url']}")

        features = []
        if structure.get("has_dark_mode"):     features.append("Dark Mode")
        if structure.get("has_animations"):    features.append("Animations")
        if structure.get("has_contact_form"):  features.append("Contact Form")
        if features:
            print(f"\n{Fore.YELLOW}  ⚡ FEATURES DETECTED:{Style.RESET_ALL}")
            for feat in features:
                print(f"     ✅ {feat}")

        nav_links = structure.get("nav_links", [])
        if nav_links:
            nav_text = ", ".join(n["text"] for n in nav_links[:6] if n["text"])
            print(f"\n{Fore.YELLOW}  🧭 NAV LINKS:{Style.RESET_ALL} {nav_text}")

        print(f"{Fore.CYAN}{'═'*52}{Style.RESET_ALL}\n")
