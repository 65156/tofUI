"""Terraform/OpenTofu log clean-up, shared by the CLI and the HTML generator."""

import re

_ANSI_ESCAPE = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')

# The first matching line is where the useful part of a plan log starts.
_START_LINE = re.compile(
    r'(Terraform|OpenTofu) will perform the following actions:'
    r'|(Terraform|OpenTofu) planned the following actions, but then encountered a problem:'
    r'|No changes\. (Your )?infrastructure matches the configuration\.'
    r'|^Changes to Outputs:',
    re.IGNORECASE,
)

# Progress lines dropped when a log has no start line (apply and early-failure logs).
_NOISE_LINE = re.compile(
    r'^\S.*: (Refreshing state\.\.\.|Refresh complete|Reading\.\.\.|Still reading\.\.\.|Read complete after)'
    r'|^Initializing (the backend|modules|provider plugins)\.\.\.'
)


def clean_terraform_logs(log_content: str) -> str:
    """Strip ANSI codes, normalise line endings and trim to the useful part."""
    cleaned = _ANSI_ESCAPE.sub('', log_content)
    cleaned = cleaned.replace('\r\n', '\n').replace('\r', '\n')
    cleaned = filter_terraform_logs(cleaned)
    return re.sub(r'\n{3,}', '\n\n', cleaned).strip()


def filter_terraform_logs(log_content: str) -> str:
    """Start at the plan itself, or drop init/refresh noise if there is no plan."""
    lines = log_content.split('\n')
    for i, line in enumerate(lines):
        if _START_LINE.search(line.strip()):
            return '\n'.join(lines[i:])
    return '\n'.join(line for line in lines if not _NOISE_LINE.match(line))
