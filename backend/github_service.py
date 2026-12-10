import os
import re
from pathlib import Path

from dotenv import load_dotenv
from github import Github, GithubException

load_dotenv(Path(__file__).resolve().parent / ".env")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
_PLACEHOLDER_TOKENS = {"your_github_token_here", "your_github_token"}


def create_fix_pr(
    repo_full_name: str,
    bug_id: int,
    bug_title: str,
    ai_explanation: str,
    ai_code_fix: str,
    file_path: str = "demo-app/index.html",
) -> str:
    if not GITHUB_TOKEN or GITHUB_TOKEN.lower() in _PLACEHOLDER_TOKENS:
        raise RuntimeError("GITHUB_TOKEN is missing or is still a placeholder in backend/.env.")

    repository_name = repo_full_name.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository_name):
        raise ValueError("github_repo must be in owner/repository format.")

    github = Github(GITHUB_TOKEN)
    try:
        repository = github.get_repo(repository_name)
        default_branch = repository.default_branch
        base_branch = repository.get_branch(default_branch)
        branch_name = f"smartbug-fix-bug-{bug_id}"

        try:
            repository.get_branch(branch_name)
        except GithubException as error:
            if error.status != 404:
                raise
        else:
            raise RuntimeError(f"Branch {branch_name} already exists; refusing to overwrite it.")

        repository.create_git_ref(
            ref=f"refs/heads/{branch_name}",
            sha=base_branch.commit.sha,
        )

        fix_path = f"fixes/bug_{bug_id}_fix.md"
        content = (
            f"# Suggested fix for bug #{bug_id}: {bug_title}\n\n"
            f"**Affected file:** `{file_path}`\n\n"
            f"## Explanation\n\n{ai_explanation}\n\n"
            f"## Suggested code fix\n\n```\n{ai_code_fix}\n```\n"
        )

        try:
            existing_file = repository.get_contents(fix_path, ref=branch_name)
        except GithubException as error:
            if error.status != 404:
                raise
            repository.create_file(
                fix_path,
                f"Add suggested fix for bug #{bug_id}",
                content,
                branch=branch_name,
            )
        else:
            repository.update_file(
                fix_path,
                f"Update suggested fix for bug #{bug_id}",
                content,
                existing_file.sha,
                branch=branch_name,
            )

        pull_request = repository.create_pull(
            title=f"SmartBug AI fix for bug #{bug_id}: {bug_title}"[:250],
            body=(
                f"## Bug analysis\n\n{ai_explanation}\n\n"
                f"Suggested code is recorded in `{fix_path}` for review. "
                "This PR does not modify the affected source file automatically."
            ),
            head=branch_name,
            base=default_branch,
        )
        return pull_request.html_url
    except GithubException as error:
        raise RuntimeError(f"GitHub API request failed with status {error.status}.") from error
    finally:
        github.close()