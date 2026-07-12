from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

from preflight import DEFAULT_API_URL, DEFAULT_FRONTEND_PORT, DEFAULT_PORT_SEARCH_LIMIT, find_available_port, generate_preflight_report


FRONTEND_ROOT = Path(__file__).resolve().parent
APP_PATH = FRONTEND_ROOT / "app.py"
SAMPLE_DOCUMENTS = {
    "Parsing Document / ds3231.pdf": FRONTEND_ROOT.parent / "Parsing Document" / "ds3231.pdf",
    "Problem Statement / Problem Statement 3.pdf": FRONTEND_ROOT.parent / "Problem Statement" / "Problem Statement 3.pdf",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Launch the HSIE Streamlit frontend with preflight checks.")
    parser.add_argument("--api-url", default=os.environ.get("HSIE_API_URL", DEFAULT_API_URL))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_FRONTEND_PORT)
    parser.add_argument("--search-ports", type=int, default=DEFAULT_PORT_SEARCH_LIMIT)
    parser.add_argument("--headless", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = generate_preflight_report(args.api_url, SAMPLE_DOCUMENTS)
    selected_port, used_requested_port = find_available_port(args.host, args.port, args.search_ports)

    print(f"Frontend preflight: backend={report['backend']['status']} api_url={args.api_url}")
    print(f"Frontend preflight: samples_available={report['available_samples']} missing_samples={report['missing_samples']}")
    print(f"Frontend preflight: port={selected_port} requested_port={args.port} exact_match={used_requested_port}")
    if report["backend"]["status"] != "ok":
        print(f"Frontend preflight warning: {report['backend']['detail']}")

    env = os.environ.copy()
    env["HSIE_API_URL"] = args.api_url

    streamlit_command: list[str] | None = None
    try:
        import streamlit  # noqa: F401

        streamlit_command = [sys.executable, "-m", "streamlit"]
    except ImportError:
        streamlit_executable = shutil.which("streamlit")
        if streamlit_executable:
            streamlit_command = [streamlit_executable]

    if streamlit_command is None:
        print("Frontend launch failed: Streamlit is not installed in this Python environment and no 'streamlit' executable was found on PATH.")
        print("Install it with: .\\.venv\\Scripts\\python.exe -m pip install -r frontend\\requirements.txt")
        return 1

    command = [
        *streamlit_command,
        "run",
        str(APP_PATH),
        "--server.address",
        args.host,
        "--server.port",
        str(selected_port),
    ]
    if args.headless:
        command.extend(["--server.headless", "true"])
    return subprocess.run(command, cwd=str(FRONTEND_ROOT), env=env, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())