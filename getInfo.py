#!/usr/bin/env python3
"""
Backward-compatible entry point preserved from CMDBWork v1.0 (2017).
Upgraded to Python 3 cross-platform agent (Windows / Linux / macOS).
"""

from agent.collector import collect_host_info, main, report_to_server

__all__ = ["collect_host_info", "report_to_server", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
