#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Mail notification settings shared by the bin/ scripts."""

import os

import agent


def get_sender_email():
    """Return the notification sender address, obtained from environment variables.
    In order of priority consider:
    1. SENDER_EMAIL environment variable (must be a complete email address)
    2. MODULE_ID@HELO_HOST
    3. MODULE_ID@<hostname -f>
    """
    if os.getenv("SENDER_EMAIL"):
        sender_email = os.environ["SENDER_EMAIL"]
    else:
        domain_part = os.getenv("HELO_HOST") or agent.get_hostname()
        sender_email = os.environ['MODULE_ID'] + '@' + domain_part
    return sender_email


def receivers():
    return [email for email in os.getenv("RECEIVER_EMAILS", "").split(",") if email]


def threshold_window():
    """Minutes within which GROUP_THRESHOLD must be reached, 0 for no limit.
    With a limit, send-threshold-mail sends the threshold mail: the CrowdSec
    email plugin cannot drop the alerts older than the limit."""
    return int(os.getenv("THRESHOLD_WINDOW", "0"))


def daily_report():
    return os.getenv("DAILY_REPORT", "True") == "True"
