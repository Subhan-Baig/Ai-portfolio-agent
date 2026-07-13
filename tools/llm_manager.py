"""
LLM Manager - Central hub for ALL Google Gemini AI interactions.

Every AI call in this project goes through this file.
This keeps AI logic in one place and makes it easy to swap models later.

Capabilities:
  - Analyze portfolio content and score it
  - Improve any text section
  - Generate project descriptions
  - Produce SEO suggestions
  - Write blog post drafts
  - Give section-specific improvement tips

Author: Portfolio AI Agent
"""

import logging
import os
import time
from typing import Any, Dict, List
from google import genai
# pyrefly: ignore [missing-import]
from google.genai import types
from dotenv import load_dotenv


logger = logging.getLogger(__name__)


class LLMManager:
    """
    Manages all interactions with the Google Gemini AI model.

   

    Usage:
        llm = LLMManager()
        analysis = llm.analyze_portfolio(portfolio_dict)
        improved = llm.improve_text("I am a developer...")
    """

    def __init__(self) -> None:
        """Initialize Gemini with the API key from .env."""
        self.api_key: str = os.getenv("GEMINI_API_KEY", "")
        model_name: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

        if not self.api_key:
            raise EnvironmentError(
                "\n❌  GEMINI_API_KEY is missing!\n"
                "    1. Copy .env.example → .env\n"
                "    2. Add your key:  GEMINI_API_KEY=your_key_here\n"
                "    Get a free key at: https://aistudio.google.com/app/apikey\n"
            )

        self.client = genai.Client(api_key=self.api_key)

        self.generate_config = types.GenerateContentConfig(
            temperature=0.2,
            top_p=0.95,
            top_k=64,
            max_output_tokens=8192,
        )

        self.model_name = model_name
        logger.info(f"✅ LLM Manager ready — model: {model_name}")

    # ─────────────────────────────────────────────────────────────
    # PRIVATE HELPERS
    # ─────────────────────────────────────────────────────────────

    def _call_api(self, prompt: str, retries: int = 3) -> str:
        """Send a prompt to Gemini and return the response text."""


        for attempt in range(retries):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=self.generate_config,
                )
                return response.text

            except Exception as e:
                wait_time = 2 ** attempt  # 1s, 2s, 4s
                logger.warning(
                    f"API attempt {attempt + 1}/{retries} failed: {e}"
                    + (f" — retrying in {wait_time}s..." if attempt < retries - 1 else "")
                )
                if attempt < retries - 1:
                    time.sleep(wait_time)
                else:
                    logger.error("❌ All Gemini API attempts failed")
                    raise

    def _truncate(self, text: str, max_chars: int = 4000) -> str:
        """Safely truncate text to stay within prompt token limits.

        Args:
            text:      Input string.
            max_chars: Maximum character count.

        Returns:
            Possibly-truncated string.
        """
        if len(text) > max_chars:
            return text[:max_chars] + "\n... [content truncated for analysis]"
        return text

    # ─────────────────────────────────────────────────────────────
    # PUBLIC AI FUNCTIONS
    # ─────────────────────────────────────────────────────────────

    def generate_content(self, prompt: str) -> str:
        """General-purpose content generation.

        Use this when none of the specialised methods below fit.

        Args:
            prompt: Your instruction/question for the AI.

        Returns:
            Generated text as a string.
        """
        logger.info("Generating content...")
        return self._call_api(prompt)

    def improve_text(
        self,
        text: str,
        context: str = "portfolio content",
        style: str = "professional",
    ) -> str:
        """Rewrite and improve a piece of text while keeping its meaning.

        Args:
            text:    The original text to improve.
            context: Where this text appears (e.g. "about section", "project card").
            style:   Target writing style ("professional", "casual", "technical").

        Returns:
            Improved version of the text.
        """
        prompt = f"""
You are an expert technical copywriter improving a developer's portfolio.

Context  : {context}
Style    : {style}
Task     : Rewrite the text below to be more engaging, clear, and {style}.

Rules:
- Keep ALL the same facts and information
- Use active voice where possible
- Be concise but impactful
- Do NOT add information that wasn't there
- Return ONLY the improved text — no explanations, no preamble

ORIGINAL TEXT:
\"\"\"
{self._truncate(text, 2000)}
\"\"\"
"""
        logger.info(f"Improving text (context: {context})...")
        return self._call_api(prompt)

    def analyze_portfolio(self, portfolio_content: Dict[str, str]) -> str:
        """Perform a comprehensive AI analysis of the full portfolio.

        Args:
            portfolio_content: Dict mapping section name → text content.
                               e.g. {"about": "I am a dev...", "skills": "Python, JS..."}

        Returns:
            Detailed analysis report as formatted text.
        """
        # Build readable content block
        content_block = "\n\n".join(
            f"=== {section.upper()} ===\n{self._truncate(content, 800)}"
            for section, content in portfolio_content.items()
            if content.strip()
        )

        prompt = f"""
You are a senior web developer and UX expert reviewing a developer's portfolio.

Analyze the portfolio content below and produce a structured report with these sections:

1. OVERALL SCORE  (X/10 — one sentence rationale)
2. STRENGTHS      (bullet list of what's working well)
3. CONTENT QUALITY
   - About section  (clarity, personality, hook)
   - Skills section (presentation, relevance, depth)
   - Projects       (descriptions, impact, technical detail)
   - Experience     (readability, achievements)
4. SEO HEALTH      (keywords, headings, meta content suggestions)
5. MISSING ELEMENTS (things that should be added)
6. PRIORITY IMPROVEMENTS (top 5 specific, actionable changes)
7. QUICK WINS  (things that can be fixed in < 10 minutes)

Be honest, specific, and constructive. Give actual examples when suggesting improvements.

PORTFOLIO CONTENT:
{content_block}
"""
        logger.info("Analyzing portfolio with Gemini...")
        return self._call_api(prompt)

    def generate_project_description(
        self,
        project_name: str,
        tech_stack: List[str],
        features: List[str],
        context: str = "",
        style: str = "professional",
    ) -> str:
        """Generate a compelling project description for a portfolio card.

        Args:
            project_name: Name of the project.
            tech_stack:   Technologies used, e.g. ["Python", "FastAPI", "PostgreSQL"].
            features:     Key features/capabilities of the project.
            context:      Extra background info (optional).
            style:        Writing style for the description.

        Returns:
            A 3-5 sentence project description ready to paste into your portfolio.
        """
        features_str = "\n".join(f"  - {f}" for f in features)
        tech_str = ", ".join(tech_stack)

        prompt = f"""
You are an expert technical copywriter writing a portfolio project description.

Project Name : {project_name}
Tech Stack   : {tech_str}
Key Features :
{features_str}
Extra Context: {context or "None"}
Style        : {style}

Write a compelling 3-5 sentence project description that:
1. Opens with an engaging hook about what the project DOES or the problem it SOLVES
2. Highlights the most impressive technical aspect
3. Mentions 2-3 key technologies naturally (not as a list)
4. States the outcome or impact (if any)
5. Uses active, confident language

Return ONLY the description. No title, no bullet points, no extra text.
"""
        logger.info(f"Generating description for project: {project_name}")
        return self._call_api(prompt)

    def generate_seo_suggestions(self, portfolio_content: Dict[str, str]) -> str:
        """Generate specific SEO improvements for the portfolio website.

        Args:
            portfolio_content: Dict of section name → content text.

        Returns:
            Formatted list of SEO recommendations with examples.
        """
        content_str = self._truncate(str(portfolio_content), 3000)

        prompt = f"""
You are an SEO specialist auditing a developer portfolio website.

Based on the portfolio content below, provide specific, actionable SEO improvements.

Format your response as:

## 1. META TAGS
- Suggested <title> tag (provide exact text)
- Suggested meta description (provide exact text, max 160 chars)
- Open Graph tags to add

## 2. KEYWORD STRATEGY
- Primary keywords to target
- Where to naturally add them in content
- Keywords that are missing

## 3. CONTENT STRUCTURE
- Heading hierarchy improvements (H1, H2, H3)
- Content gaps to fill
- Internal linking opportunities

## 4. TECHNICAL SEO
- Schema markup to add (provide JSON-LD snippet)
- Image alt text recommendations
- Mobile/performance considerations

## 5. QUICK SEO WINS (do these first)
- 3-5 changes that will have immediate impact

PORTFOLIO CONTENT:
{content_str}
"""
        logger.info("Generating SEO suggestions...")
        return self._call_api(prompt)

    def generate_blog_content(
        self,
        topic: str,
        style: str = "technical",
        length: str = "medium",
    ) -> str:
        """Draft a complete blog post on any technical topic.

        Args:
            topic:  The blog post subject.
            style:  "technical", "tutorial", "opinion", or "casual".
            length: "short" (~600w), "medium" (~1000w), or "long" (~1800w).

        Returns:
            Full blog post in Markdown format (title + body).
        """
        word_targets = {"short": "500-700", "medium": "900-1100", "long": "1600-1800"}
        word_count = word_targets.get(length, "900-1100")

        prompt = f"""
You are an expert technical blogger writing for a software developer's portfolio site.

Topic      : {topic}
Style      : {style}
Word count : approximately {word_count} words

Write a complete blog post that:
- Has a catchy, SEO-friendly title
- Opens with a compelling hook (story, question, or surprising fact)
- Uses clear ## and ### headings to structure content
- Includes practical code examples or analogies where helpful
- Ends with a concise conclusion and call-to-action
- Sounds like a real expert, not generic AI text

Format:
TITLE: [Your title here]

[Full blog post in Markdown]
"""
        logger.info(f"Generating blog post on: {topic}")
        return self._call_api(prompt)

    def suggest_improvements(
        self, section: str, content: str, preferences: Dict[str, Any]
    ) -> str:
        """Give targeted improvement suggestions for a specific portfolio section.

        Args:
            section:     Section name, e.g. "about", "skills", "projects".
            content:     Current HTML/text content of that section.
            preferences: User preferences dict from MemoryManager.

        Returns:
            Specific, prioritized improvement suggestions.
        """
        style = preferences.get("writing_style", "professional")
        length_pref = preferences.get("description_length", "medium")

        prompt = f"""
You are an expert portfolio consultant reviewing a developer's "{section}" section.

User preferences:
  - Writing style     : {style}
  - Description length: {length_pref}

CURRENT SECTION CONTENT:
\"\"\"
{self._truncate(content, 2000)}
\"\"\"

Give specific, prioritized improvement suggestions for the {section} section:

## WHAT'S MISSING
List important information or elements that should be added.

## WHAT TO CHANGE
Specific edits to improve existing content (quote the original, show the fix).

## WHAT'S WORKING
Elements already done well — don't change these.

## TOP 3 PRIORITY ACTIONS
The three most impactful changes, in order of importance.

## EXAMPLE IMPROVEMENT
Rewrite one key paragraph/element to demonstrate the improvements.

Keep suggestions concrete and achievable. Match the {style} writing style.
"""
        logger.info(f"Generating improvement suggestions for: {section}")
        return self._call_api(prompt)

    def generate_about_section(
        self,
        name: str,
        role: str,
        skills: List[str],
        experience_years: int,
        bio_notes: str,
        style: str = "professional",
    ) -> str:
        """Generate a full About Me section from scratch.

        Args:
            name:             Developer's name.
            role:             Current/target role, e.g. "Full Stack Developer".
            skills:           Top skills to highlight.
            experience_years: Years of experience (0 = student/fresher).
            bio_notes:        Any personal details to include.
            style:            Writing style.

        Returns:
            A complete About Me section in HTML-ready plain text.
        """
        exp_str = (
            f"{experience_years} years of experience"
            if experience_years > 0
            else "currently studying / building projects"
        )

        prompt = f"""
You are writing an "About Me" section for a developer portfolio.

Developer Info:
  Name            : {name}
  Role            : {role}
  Experience      : {exp_str}
  Key skills      : {', '.join(skills)}
  Additional notes: {bio_notes or 'None'}
  Style           : {style}

Write a compelling 3-4 paragraph About Me section that:
1. Opens with a strong hook (NOT "Hello, I am [name]")
2. Explains who they are professionally and what they're passionate about
3. Highlights their key skills and experience naturally
4. Ends with what they're looking for / what drives them
5. Sounds human and authentic, not like an AI template

Return ONLY the paragraph text, no headings, no labels.
"""
        logger.info(f"Generating About section for: {name}")
        return self._call_api(prompt)

    def review_and_score_section(self, section: str, content: str) -> str:
        """Quick score and one-paragraph review of a portfolio section.

        Args:
            section: Name of the section.
            content: Text content of the section.

        Returns:
            Score (X/10) + short review.
        """
        prompt = f"""
Review this "{section}" section from a developer portfolio.

Respond with:
Score: X/10
Review: [2-3 sentences. Be specific. Mention the best and worst thing.]
Top fix: [The single most important thing to change]

SECTION CONTENT:
{self._truncate(content, 1500)}
"""
        return self._call_api(prompt)
