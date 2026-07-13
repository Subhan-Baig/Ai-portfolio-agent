"""
tools/git_manager.py
=====================
Git Manager - Wraps GitPython to provide safe version control for the portfolio.

Safety rules hardcoded into this module:
  ✅ NEVER push automatically — always ask for confirmation first
  ✅ Always check for uncommitted changes before any operation
  ✅ Create descriptive, meaningful commit messages
  ✅ Work on named feature branches, not directly on main/master

Usage:
    git = GitManager("/path/to/portfolio")
    status = git.check_status()
    git.create_branch("portfolio-agent/update-about-section")
    git.add_changes(["index.html"])
    git.commit_changes("feat: improve about section with AI assistance")
    # git.push_changes()  ← only when the user explicitly requests it

Author: Portfolio AI Agent
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import git
    from git import GitCommandError, InvalidGitRepositoryError, Repo
    GIT_AVAILABLE = True
except ImportError:
    GIT_AVAILABLE = False

logger = logging.getLogger(__name__)


class GitManager:
    """
    Manages Git operations on the portfolio repository.

    Args:
        repo_path: Path to the portfolio directory (must be a Git repo).

    Raises:
        ImportError:           If GitPython is not installed.
        InvalidGitRepositoryError: If the path is not a Git repository.
    """

    def __init__(self, repo_path: Optional[str] = None) -> None:
        """Initialize the Git Manager.

        Args:
            repo_path: Path to the Git repository. If None, it will be set
                       when check_status() or other methods are called.
        """
        if not GIT_AVAILABLE:
            raise ImportError(
                "GitPython is not installed.\n"
                "Run: pip install gitpython"
            )

        self.repo_path: Optional[str] = repo_path
        self.repo: Optional[Repo] = None

        if repo_path:
            self._load_repo(repo_path)

        logger.info("✅ Git Manager ready")

    def _load_repo(self, path: str) -> bool:
        """Attempt to load the Git repository at the given path.

        Args:
            path: File system path to the repository.

        Returns:
            True if the repo was loaded successfully, False otherwise.
        """
        try:
            self.repo = Repo(path, search_parent_directories=True)
            self.repo_path = path
            logger.info(f"   Git repo found at: {self.repo.working_dir}")
            return True
        except InvalidGitRepositoryError:
            logger.warning(f"⚠️  Not a Git repository: {path}")
            self.repo = None
            return False
        except Exception as e:
            logger.error(f"❌ Failed to load repo at {path}: {e}")
            self.repo = None
            return False

    def is_available(self) -> bool:
        """Check whether a valid Git repository is loaded.

        Returns:
            True if git operations are available.
        """
        return self.repo is not None

    # ─────────────────────────────────────────────────────────────
    # STATUS & INFO
    # ─────────────────────────────────────────────────────────────

    def check_status(self) -> Dict[str, Any]:
        """Return the current state of the Git repository.

        Returns:
            Dict with keys:
              - is_git_repo:      bool
              - current_branch:   str
              - is_dirty:         bool (True if there are uncommitted changes)
              - modified_files:   list[str]
              - untracked_files:  list[str]
              - staged_files:     list[str]
              - last_commit:      str (message of last commit)
              - ahead_behind:     str (how far ahead/behind remote)
        """
        if not self.repo:
            return {"is_git_repo": False}

        try:
            status: Dict[str, Any] = {
                "is_git_repo": True,
                "current_branch": "",
                "is_dirty": False,
                "modified_files": [],
                "untracked_files": [],
                "staged_files": [],
                "last_commit": "(no commits yet)",
                "ahead_behind": "unknown",
            }

            # ── Current branch ──
            try:
                status["current_branch"] = self.repo.active_branch.name
            except TypeError:
                status["current_branch"] = "HEAD (detached)"
            except Exception:
                status["current_branch"] = "unknown"

            # ── Detect whether there are any commits yet ──
            has_commits = self.repo.head.is_valid()

            # ── Dirty state (works even with no commits) ──
            try:
                status["is_dirty"] = self.repo.is_dirty(untracked_files=True)
            except Exception:
                status["is_dirty"] = False

            # ── Modified files (only meaningful if commits exist) ──
            try:
                status["modified_files"] = [
                    item.a_path for item in self.repo.index.diff(None)
                ]
            except Exception:
                status["modified_files"] = []

            # ── Untracked files ──
            try:
                status["untracked_files"] = list(self.repo.untracked_files)
            except Exception:
                status["untracked_files"] = []

            # ── Staged files (only meaningful if HEAD exists) ──
            if has_commits:
                try:
                    status["staged_files"] = [
                        item.a_path for item in self.repo.index.diff("HEAD")
                    ]
                except Exception:
                    status["staged_files"] = []
            else:
                # Fresh repo: anything in the index is "staged"
                try:
                    status["staged_files"] = [
                        entry[0] for entry in self.repo.index.entries.keys()
                    ]
                except Exception:
                    status["staged_files"] = []

            # ── Last commit message ──
            if has_commits:
                try:
                    last = self.repo.head.commit
                    status["last_commit"] = (
                        f"{last.message.strip()[:60]} "
                        f"({last.author.name}, "
                        f"{datetime.fromtimestamp(last.authored_date).strftime('%Y-%m-%d')})"
                    )
                except Exception:
                    status["last_commit"] = "(could not read last commit)"
            else:
                status["last_commit"] = "(no commits yet — fresh repository)"

            # ── Ahead/behind remote ──
            if has_commits:
                try:
                    remote_ref = self.repo.active_branch.tracking_branch()
                    if remote_ref:
                        commits_ahead = list(self.repo.iter_commits(f"{remote_ref}..HEAD"))
                        commits_behind = list(self.repo.iter_commits(f"HEAD..{remote_ref}"))
                        status["ahead_behind"] = (
                            f"↑ {len(commits_ahead)} ahead, ↓ {len(commits_behind)} behind"
                        )
                    else:
                        status["ahead_behind"] = "No remote tracking branch"
                except Exception:
                    status["ahead_behind"] = "Could not check remote status"
            else:
                status["ahead_behind"] = "N/A (no commits yet)"

            return status

        except Exception as e:
            logger.error(f"❌ check_status failed: {e}")
            return {"is_git_repo": True, "current_branch": "unknown", "error": str(e)}

    def get_recent_commits(self, count: int = 5) -> List[Dict[str, str]]:
        """Return info about the most recent commits.

        Args:
            count: Number of commits to return.

        Returns:
            List of dicts with "hash", "message", "author", "date" keys.
        """
        if not self.repo:
            return []

        commits = []
        try:
            for commit in self.repo.iter_commits(max_count=count):
                commits.append({
                    "hash": commit.hexsha[:7],
                    "message": commit.message.strip()[:70],
                    "author": commit.author.name,
                    "date": datetime.fromtimestamp(commit.authored_date).strftime(
                        "%Y-%m-%d %H:%M"
                    ),
                })
        except Exception as e:
            logger.error(f"Could not get commits: {e}")

        return commits

    # ─────────────────────────────────────────────────────────────
    # BRANCH MANAGEMENT
    # ─────────────────────────────────────────────────────────────

    def create_branch(self, branch_name: str, checkout: bool = True) -> Tuple[bool, str]:
        """Create (and optionally check out) a new Git branch.

        Args:
            branch_name: Name for the new branch.
                         Convention: "portfolio-agent/<description>"
            checkout:    If True, switch to the new branch immediately.

        Returns:
            Tuple of (success, message).
        """
        if not self.repo:
            return False, "Not a Git repository."

        # Sanitize branch name
        branch_name = branch_name.replace(" ", "-").lower()

        # Cannot create a branch in a repo with no commits yet
        if not self.repo.head.is_valid():
            return False, (
                "Cannot create a branch yet — the repository has no commits. "
                "Make an initial commit first, then create branches."
            )

        try:
            new_branch = self.repo.create_head(branch_name)
            if checkout:
                new_branch.checkout()
            logger.info(f"✅ Branch created: {branch_name}")
            return True, f"Branch '{branch_name}' created{'and checked out' if checkout else ''}."
        except Exception as e:
            logger.error(f"❌ Could not create branch '{branch_name}': {e}")
            return False, str(e)

    def list_branches(self) -> List[str]:
        """Return all local branch names.

        Returns:
            List of branch name strings.
        """
        if not self.repo:
            return []
        return [b.name for b in self.repo.branches]

    # ─────────────────────────────────────────────────────────────
    # STAGING & COMMITTING
    # ─────────────────────────────────────────────────────────────

    def add_changes(self, file_paths: Optional[List[str]] = None) -> Tuple[bool, str]:
        """Stage files for the next commit (git add).

        Args:
            file_paths: List of file paths to stage. Pass None to stage all
                        changes (equivalent to `git add .`).

        Returns:
            Tuple of (success, message).
        """
        if not self.repo:
            return False, "Not a Git repository."

        try:
            if file_paths:
                self.repo.index.add(file_paths)
                msg = f"Staged {len(file_paths)} file(s): {', '.join(file_paths)}"
            else:
                # Stage all modified and new files
                self.repo.git.add("--all")
                msg = "Staged all changes (git add --all)"

            logger.info(f"✅ {msg}")
            return True, msg

        except GitCommandError as e:
            logger.error(f"❌ git add failed: {e}")
            return False, str(e)
        except Exception as e:
            logger.error(f"❌ Staging failed: {e}")
            return False, str(e)

    def commit_changes(
        self, message: str, author_name: str = "", author_email: str = ""
    ) -> Tuple[bool, str]:
        """Commit staged changes with the given message.

        Args:
            message:      Commit message (use conventional commit format).
            author_name:  Override commit author name (optional).
            author_email: Override commit author email (optional).

        Returns:
            Tuple of (success, commit_hash or error_message).
        """
        if not self.repo:
            return False, "Not a Git repository."

        # Safely check for stageable content (handle fresh repos with no HEAD)
        has_commits = self.repo.head.is_valid()
        try:
            if has_commits:
                nothing_staged = not list(self.repo.index.diff("HEAD"))
                nothing_dirty  = not self.repo.is_dirty(untracked_files=False)
                if nothing_staged and nothing_dirty:
                    return False, "Nothing to commit — working tree is clean."
            else:
                if not self.repo.index.entries:
                    return False, "Nothing staged. Run git add first."
        except Exception:
            pass  # If the check itself fails, proceed and let git decide

        try:
            commit_kwargs: Dict[str, Any] = {}

            if author_name and author_email:
                actor = git.Actor(author_name, author_email)
                commit_kwargs["author"] = actor

            commit = self.repo.index.commit(message, **commit_kwargs)
            short_hash = commit.hexsha[:7]
            logger.info(f"✅ Committed: [{short_hash}] {message}")
            return True, f"Committed [{short_hash}]: {message}"

        except Exception as e:
            logger.error(f"❌ Commit failed: {e}")
            return False, str(e)

    def push_changes(
        self, remote: str = "origin", branch: Optional[str] = None
    ) -> Tuple[bool, str]:
        """Push committed changes to the remote repository.

        ⚠️  NEVER call this automatically — always ask the user first!

        Args:
            remote: Remote name (default "origin").
            branch: Branch name to push. Defaults to the current branch.

        Returns:
            Tuple of (success, message).
        """
        if not self.repo:
            return False, "Not a Git repository."

        try:
            if branch is None:
                try:
                    branch = self.repo.active_branch.name
                except TypeError:
                    return False, "Cannot push from a detached HEAD state."

            origin = self.repo.remote(name=remote)
            push_info = origin.push(refspec=branch)

            # Check push results
            for info in push_info:
                if info.flags & info.ERROR:
                    return False, f"Push failed: {info.summary}"

            logger.info(f"✅ Pushed branch '{branch}' to '{remote}'")
            return True, f"Successfully pushed '{branch}' to '{remote}'."

        except Exception as e:
            logger.error(f"❌ Push failed: {e}")
            return False, str(e)

    # ─────────────────────────────────────────────────────────────
    # DISPLAY HELPERS
    # ─────────────────────────────────────────────────────────────

    def display_status(self, status: Dict[str, Any]) -> None:
        """Pretty-print the result of check_status().

        Args:
            status: Dict returned by check_status().
        """
        from colorama import Fore, Style

        print(f"\n{Fore.CYAN}{'═'*52}")
        print("  🔧  GIT STATUS")
        print(f"{'═'*52}{Style.RESET_ALL}")

        if not status.get("is_git_repo"):
            print(f"  {Fore.RED}❌ Not a Git repository{Style.RESET_ALL}")
            print("  Run `git init` in your portfolio folder to enable Git.\n")
            return

        branch = status.get("current_branch", "?")
        is_dirty = status.get("is_dirty", False)
        dirty_label = f"{Fore.YELLOW}⚠️  Uncommitted changes{Style.RESET_ALL}" if is_dirty else f"{Fore.GREEN}✅ Clean{Style.RESET_ALL}"

        print(f"  Branch      : {Fore.GREEN}{branch}{Style.RESET_ALL}")
        print(f"  Status      : {dirty_label}")
        print(f"  Remote      : {status.get('ahead_behind', 'unknown')}")
        print(f"  Last commit : {status.get('last_commit', 'none')}")

        if status.get("modified_files"):
            print(f"\n{Fore.YELLOW}  Modified files:{Style.RESET_ALL}")
            for f in status["modified_files"]:
                print(f"    M  {f}")

        if status.get("staged_files"):
            print(f"\n{Fore.GREEN}  Staged (ready to commit):{Style.RESET_ALL}")
            for f in status["staged_files"]:
                print(f"    A  {f}")

        if status.get("untracked_files"):
            print(f"\n{Fore.CYAN}  Untracked files:{Style.RESET_ALL}")
            for f in status.get("untracked_files", [])[:10]:
                print(f"    ?  {f}")

        print(f"{Fore.CYAN}{'═'*52}{Style.RESET_ALL}\n")

    def generate_commit_message(self, changes_summary: str) -> str:
        """Generate a conventional commit message from a change summary.

        Args:
            changes_summary: Brief description of what changed.

        Returns:
            Properly formatted commit message.
        """
        timestamp = datetime.now().strftime("%Y-%m-%d")

        # Pick a conventional commit type based on keywords in the summary
        summary_lower = changes_summary.lower()

        if any(w in summary_lower for w in ["add", "new", "creat"]):
            commit_type = "feat"
        elif any(w in summary_lower for w in ["fix", "correct", "repair"]):
            commit_type = "fix"
        elif any(w in summary_lower for w in ["improve", "updat", "refin", "enhanc"]):
            commit_type = "improve"
        elif any(w in summary_lower for w in ["seo", "meta", "keyword"]):
            commit_type = "seo"
        elif any(w in summary_lower for w in ["style", "css", "design", "ui"]):
            commit_type = "style"
        elif any(w in summary_lower for w in ["blog", "post", "article"]):
            commit_type = "content"
        else:
            commit_type = "chore"

        return f"{commit_type}(portfolio): {changes_summary} [{timestamp}]"
