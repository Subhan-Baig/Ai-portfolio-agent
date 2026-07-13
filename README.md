# 🤖 Portfolio AI Agent

An intelligent Python-based AI agent that autonomously analyzes, improves, and manages your developer portfolio — powered by **Google Gemini AI**.

The agent reads your portfolio's HTML, CSS, and JS files, understands your content, suggests improvements, makes safe edits, and even commits changes to Git — all from an interactive terminal menu.

---

## ✨ Features

| Feature | Description |
|---|---|
| 📂 **Portfolio Scanner** | Recursively scans your portfolio folder, parses HTML with BeautifulSoup, and extracts every section's content |
| 🔍 **AI Analysis** | Sends your portfolio to Gemini and gets a detailed report with scores, strengths, and weaknesses |
| ✏️ **AI-Assisted Editing** | Select any section, let the AI rewrite it, preview the change, then apply it with one keypress |
| 💡 **Smart Suggestions** | Gets specific, actionable improvement suggestions per section (with explanations for each one) |
| ➕ **Project Generator** | Collects your project details, generates a compelling description with AI, and adds an HTML card to your portfolio |
| 📝 **Blog Writer** | Drafts complete blog posts (technical, tutorial, opinion, or casual) in Markdown format |
| 🔎 **SEO Audit** | Analyzes your portfolio for SEO gaps and gives you exact meta tags, keywords, and schema markup to add |
| 💾 **Backup System** | Creates a timestamped backup before EVERY edit — zero risk of data loss |
| 🧠 **Memory System** | Remembers your preferences, previous changes, AI notes, and full action history across sessions |
| 🔧 **Git Integration** | Stage, commit, branch, and push — with conventional commit messages generated automatically |

---

## 📋 Requirements

- Python **3.9** or higher
- A Google Gemini API key (free tier available)
- Your portfolio must be a folder with at least one `.html` file
- Git (optional — only needed for Git operations)

---

## 🚀 Installation

### Step 1 — Clone or download this project

```bash
git clone https://github.com/your-username/portfolio-agent.git
cd portfolio-agent
```

Or just download and extract the ZIP file.

---

### Step 2 — Create a virtual environment

A virtual environment keeps the agent's dependencies isolated from your system Python.

**On macOS / Linux:**
```bash
python3 -m venv venv
```

**On Windows:**
```bash
python -m venv venv
```

This creates a folder called `venv/` in your project directory.

---

### Step 3 — Activate the virtual environment

You must activate the virtual environment every time you open a new terminal to run the agent.

**On macOS / Linux:**
```bash
source venv/bin/activate
```

**On Windows (Command Prompt):**
```bash
venv\Scripts\activate.bat
```

**On Windows (PowerShell):**
```bash
venv\Scripts\Activate.ps1
```

When activated, your terminal prompt will show `(venv)` at the start — that's how you know it's working.

---

### Step 4 — Install dependencies

```bash
pip install -r requirements.txt
```

This installs all required packages:

| Package | Purpose |
|---|---|
| `google-generativeai` | Official Google Gemini AI SDK |
| `python-dotenv` | Loads API key and config from `.env` file |
| `requests` | HTTP library (used for any web calls) |
| `gitpython` | Python interface for Git operations |
| `beautifulsoup4` | HTML parsing and content extraction |
| `lxml` | Fast HTML parser (used by BeautifulSoup) |
| `colorama` | Cross-platform terminal colors |

---

### Step 5 — Set up your Gemini API key

#### Get a free API key

1. Go to [https://aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
2. Sign in with your Google account
3. Click **Create API Key**
4. Copy the key (it looks like `AIzaSy...`)

#### Create your `.env` file

Create a new file named `.env` inside the `portfolio-agent/` folder:

```bash
touch .env      # macOS / Linux
type nul > .env  # Windows
```

Open `.env` in any text editor and add the following:

```env
# ✅ Required — your Gemini API key
GEMINI_API_KEY=AIzaYourActualKeyHere

# ✅ Required — path to your portfolio folder (relative or absolute)
PORTFOLIO_PATH=/home/yourname/projects/my-portfolio

# Optional — which Gemini model to use (default: gemini-flash-latest)
GEMINI_MODEL=gemini-flash-latest

# Optional — log verbosity (default: INFO)
LOG_LEVEL=INFO
```

> ⚠️ **Never commit your `.env` file to Git!** It's already listed in `.gitignore` so this is handled automatically.

---

### Step 6 — Point the agent at your portfolio

The agent needs to know where your portfolio files live. Set `PORTFOLIO_PATH` in `.env`:

```env
# Relative path (portfolio folder is one level up from portfolio-agent/)
PORTFOLIO_PATH=../website


```

The agent looks for `.html`, `.css`, and `.js` files in that folder and subfolders.

---

## ▶️ Running the Agent

Make sure your virtual environment is activated, then:

```bash
python main.py
```

You'll see the welcome banner and a status line showing whether AI and Git are connected:

```
╔══════════════════════════════════════════════╗
║     🤖  Portfolio AI Agent  v1.0             ║
║     Powered by Google Gemini                 ║
╚══════════════════════════════════════════════╝

  Welcome back! Last action: analysis on 2025-01-15
  Portfolio path: ../website
  AI Gemini    : Available ✅
```

Then the main menu appears. Type a number and press Enter to choose an action.

---

## 🗂 Project Structure

```
portfolio-agent/
│
├── main.py                   # 🚀 Entry point — run this file
│
├── tools/                    # All agent capabilities
│   ├── __init__.py           # Makes tools/ a Python package
│   ├── memory_manager.py     # Reads/writes memory.json
│   ├── llm_manager.py        # All Google Gemini API calls
│   ├── portfolio_reader.py   # Scans & parses HTML/CSS/JS files
│   ├── portfolio_editor.py   # Safely edits portfolio files
│   └── git_manager.py        # Git operations via GitPython
│
├── memory/
│   └── memory.json           # 🧠 Agent's persistent memory (auto-created)
│
├── logs/                     # 📋 Auto-generated log files
│   └── .gitkeep
│
├── backups/                  # 💾 Auto-created before every edit
│   └── .gitkeep
│
├── .env                      # 🔐 Your secrets — create this yourself (not committed to Git)
├── .gitignore                # Excludes .env, logs, backups, venv
├── requirements.txt          # Python dependencies
└── README.md                 # This file
```

### What each tool does

| File | Responsibility |
|---|---|
| `main.py` | Starts the CLI, shows menus, coordinates all tools |
| `memory_manager.py` | All read/write operations on `memory/memory.json` |
| `llm_manager.py` | Every AI call goes through here — analysis, rewriting, generating |
| `portfolio_reader.py` | Finds HTML files, extracts section text, detects page structure |
| `portfolio_editor.py` | Applies changes to HTML, creates backups, generates project cards |
| `git_manager.py` | Wraps GitPython for status, commit, branch, push operations |

---

## 🧠 Memory System

The agent has a persistent memory stored in `memory/memory.json`. It automatically:

- **Loads** memory before every session
- **Uses** stored preferences when generating AI content
- **Updates** memory after every successful action
- **Never deletes** history — it only appends

### What gets remembered

```json
{
  "user_preferences": {
    "theme": "dark",
    "writing_style": "professional",
    "description_length": "short",
    "auto_backup": true,
    "confirm_before_changes": true
  },
  "portfolio_history": [
    {
      "action": "analysis",
      "timestamp": "2025-01-15T14:32:00",
      "details": { "sections": ["about", "skills", "projects"] }
    }
  ],
  "projects_added": [
    {
      "name": "AI Threat Detection System",
      "tech_stack": ["Python", "TensorFlow", "FastAPI"],
      "added_at": "2025-01-15T15:00:00"
    }
  ],
  "agent_notes": [
    {
      "note": "About section needs a stronger opening hook",
      "category": "suggestion",
      "timestamp": "2025-01-15T14:32:05"
    }
  ],
  "last_actions": [...],
  "analysis_history": [...],
  "recommendations_history": [...]
}
```

### Memory functions (in `tools/memory_manager.py`)

| Function | Purpose |
|---|---|
| `load_memory()` | Read `memory.json` from disk into memory |
| `save_memory()` | Write current memory state back to disk |
| `update_memory(key, value)` | Update a single key (supports `"user_preferences.theme"` dot-notation) |
| `add_history(action, details)` | Append an event to the full history log |
| `get_preferences()` | Return the user preferences dict |
| `store_agent_note(note, category)` | Save an AI observation for future sessions |
| `get_previous_actions(limit)` | Get the N most recent actions (newest first) |
| `add_project(project_info)` | Track a newly added project |
| `save_analysis(data)` | Store an analysis result (keeps last 5) |
| `save_recommendation(section, text)` | Store an AI recommendation (keeps last 20) |
| `display_summary()` | Print a formatted memory summary to the terminal |

---

## 🔒 Safety System

The agent is designed to **never destroy your work**:

1. **Before every edit** → a timestamped backup is created in `backups/<timestamp>/`
2. **Proposed changes are shown** → you see a diff preview before anything is written
3. **Explicit confirmation required** → you type `y` to apply any change
4. **Restore from backup** → if something goes wrong, the agent offers to restore automatically
5. **Git is never pushed automatically** → pushing always requires your explicit confirmation

---

## 📋 Logging

Every session creates a new log file in `logs/` with a timestamp:

```
logs/agent_20250115_143200.log
```

Logs capture:
- All AI calls made
- Files read and modified
- Backup paths created
- Memory updates
- Any errors with full tracebacks

The console only shows `INFO` level messages. The log file captures everything including `DEBUG`.

---

## 💡 Usage Tips

**Tip 1 — Always scan before editing**

The agent needs to know your portfolio structure before it can edit it. Use option `1` (Scan Portfolio) first.

**Tip 2 — Update your preferences first**

Go to option `10` (Update Preferences) and set your writing style (`professional`, `technical`, `casual`) so all AI content matches your voice.

**Tip 3 — Use suggestions before editing**

Run option `4` (Generate Suggestions) to see what needs improvement before making any changes. Suggestions are saved to memory so you can review them later.

**Tip 4 — Git branching workflow**

Before editing, create a Git branch (option `8` → `3`) named something like `portfolio-agent/improve-about`. This keeps your main branch clean.

**Tip 5 — Save reports to files**

After analyses and SEO audits, the agent offers to save the report to `logs/`. Say yes — it's a useful reference to track improvement over time.

---

## ❓ Troubleshooting

**`GEMINI_API_KEY not found` error**

- Make sure you created `.env` (not just `.env.example`)
- Check there are no spaces around the `=` sign: `GEMINI_API_KEY=yourkey`
- Restart the agent after editing `.env`

**`Portfolio path not found` error**

- Check `PORTFOLIO_PATH` in your `.env` file
- Try using an absolute path: `/home/user/my-portfolio` or `C:\Users\user\my-portfolio`
- The path must point to a folder containing `.html` files

**`Not a Git repository` warning**

- This is not an error — Git features are optional
- To enable Git, run `git init` inside your portfolio folder

**`No sections found` after scanning**

- The agent looks for HTML elements with common IDs like `#about`, `#skills`, `#projects`
- If your portfolio uses different IDs, the agent will still extract `<section>` tags
- Check that your `PORTFOLIO_PATH` points to the right folder

**AI responses are slow**

- Check your internet connection
- The agent retries failed calls 3 times with exponential backoff

---

## 🛠 Extending the Agent

The modular architecture makes it easy to add features:

- **New AI capability** → add a method to `tools/llm_manager.py`
- **New portfolio operation** → add a method to `tools/portfolio_editor.py`
- **New menu option** → add a `run_*` method to `main.py` and register it in `menu_actions`
 - **New memory field** → add it to `DEFAULT_MEMORY` in `tools/memory_manager.py`

---

*Built with Python 🐍 · Google Gemini AI 🤖 · BeautifulSoup 🍜 · GitPython 🌿*
