"""
CaptchaForge — main entry point.

Usage:
    python main.py server            # Start the web GUI + REST API
    python main.py generate          # CLI: generate one captcha
    python main.py batch -n 10       # CLI: generate 10 captchas
    python main.py verify -s <id> -a <answer>
    python main.py info
    python main.py quick             # Interactive test shortcut
    python main.py --help
"""

import os
import sys

# Make the package importable when running from the project root
sys.path.insert(0, os.path.dirname(__file__))

from captcha_forge.cli.commands import cli

if __name__ == "__main__":
    cli()
