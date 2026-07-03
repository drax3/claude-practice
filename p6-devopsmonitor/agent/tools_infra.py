import os
import json
import subprocess
import requests
from datetime import datetime
from pathlib import Path
from langchain.tools import tool
from memory.store import save_incident

REPORTS_DIR = Path("/data/reports")
DRY_RUN     = os.environ.get("DRY_RUN", "true").lower() == "true"

JENKINS_URL  = os.environ.get("JENKINS_URL", "http://localhost:8080")
JENKINS_USER = os.environ.get("JENKINS_USER", "admin")
JENKINS_TOKEN= os.environ.get("JENKINS_TOKEN", "")


@tool
def analyse_log_chunk(log_text: str) -> str:
    """Analyse a chunk of log lines and identify anomalies.
    Input: raw log text, multiple lines separated by newlines.
    Returns: structured analysis with severity and detected patterns."""
    try:
        lines  = log_text.strip().split("\n")
        issues = []

        error_count    = 0
        critical_count = 0
        warning_count  = 0
        repeated = {}   # track repeated errors

        for line in lines:
            line_upper = line.upper()

            if "CRITICAL" in line_upper:
                critical_count += 1
                issues.append({"severity": "critical", "line": line.strip()})

            elif "ERROR" in line_upper:
                error_count += 1
                # Track repetition — same error 3+ times = escalate
                key = line[30:60] if len(line) > 60 else line
                repeated[key] = repeated.get(key, 0) + 1
                if repeated[key] >= 3:
                    issues.append({
                        "severity": "critical",
                        "line": f"REPEATED {repeated[key]}x: {line.strip()}"
                    })
                else:
                    issues.append({"severity": "error", "line": line.strip()})

            elif "WARNING" in line_upper or "WARN" in line_upper:
                warning_count += 1
                issues.append({"severity": "warning", "line": line.strip()})

        if not issues:
            return "No anomalies detected in this log chunk."

        # Determine overall severity
        if critical_count > 0 or any(
            i["severity"] == "critical" for i in issues
        ):
            overall = "CRITICAL"
        elif error_count >= 3:
            overall = "CRITICAL"
        elif error_count > 0:
            overall = "ERROR"
        else:
            overall = "WARNING"

        summary = f"Overall: {overall}\n"
        summary += f"Counts — Critical: {critical_count}, "
        summary += f"Errors: {error_count}, Warnings: {warning_count}\n\n"
        summary += "Issues detected:\n"
        for issue in issues:
            summary += f"  [{issue['severity'].upper()}] {issue['line']}\n"

        return summary

    except Exception as e:
        return f"Error analysing logs: {e}"


@tool
def trigger_jenkins_job(job_name: str) -> str:
    """Trigger a Jenkins pipeline job.
    Input: Jenkins job name to trigger, e.g. 'deploy-hotfix' or 'restart-service'
    In DRY_RUN mode, simulates the trigger without calling Jenkins.
    Use this for CRITICAL issues that need immediate remediation."""
    try:
        if DRY_RUN:
            msg = (f"[DRY RUN] Would trigger Jenkins job: '{job_name}' "
                   f"at {JENKINS_URL}/job/{job_name}/build")
            print(f"\n  🔧 {msg}")
            save_incident(
                severity    = "critical",
                description = f"Jenkins job triggered: {job_name}",
                action_taken= f"DRY RUN: {msg}",
                log_lines   = ""
            )
            return msg

        # Real Jenkins API call
        url      = f"{JENKINS_URL}/job/{job_name}/build"
        response = requests.post(
            url,
            auth    = (JENKINS_USER, JENKINS_TOKEN),
            timeout = 10
        )
        if response.status_code in (200, 201):
            result = f"Jenkins job '{job_name}' triggered successfully"
            save_incident("critical", f"Triggered {job_name}",
                         result, "")
            return result
        else:
            return f"Jenkins returned {response.status_code}: {response.text}"

    except Exception as e:
        return f"Error triggering Jenkins: {e}"


@tool
def restart_docker_container(container_name: str) -> str:
    """Restart a Docker container by name.
    Input: container name, e.g. 'django-app' or 'postgres-db'
    In DRY_RUN mode, simulates restart without actually doing it.
    Use this when a service is crashed or unresponsive."""
    try:
        if DRY_RUN:
            msg = f"[DRY RUN] Would run: docker restart {container_name}"
            print(f"\n  🐳 {msg}")
            save_incident(
                severity    = "critical",
                description = f"Container restart requested: {container_name}",
                action_taken= f"DRY RUN: {msg}",
                log_lines   = ""
            )
            return msg

        # Real Docker restart
        result = subprocess.run(
            ["docker", "restart", container_name],
            capture_output = True,
            text           = True,
            timeout        = 30
        )
        if result.returncode == 0:
            msg = f"Container '{container_name}' restarted successfully"
            save_incident("critical", f"Restarted {container_name}",
                         msg, "")
            return msg
        else:
            return f"Docker error: {result.stderr}"

    except Exception as e:
        return f"Error restarting container: {e}"


@tool
def send_alert(alert_input: str) -> str:
    """Send an alert for a detected issue.
    Input format: 'severity | message'
    Severity options: info, warning, critical
    Example: 'critical | Database connection failing repeatedly'
    Use this to log every significant issue found, regardless of other actions."""
    try:
        parts    = alert_input.split("|", 1)
        severity = parts[0].strip().lower() if len(parts) > 1 else "warning"
        message  = parts[1].strip() if len(parts) > 1 else alert_input.strip()

        if severity not in ("info", "warning", "critical"):
            severity = "warning"

        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        alert_msg = f"[{timestamp}] [{severity.upper()}] {message}"

        # Write to alert log
        alert_file = Path("/data/reports/alerts.log")
        alert_file.parent.mkdir(parents=True, exist_ok=True)
        with open(alert_file, "a") as f:
            f.write(alert_msg + "\n")

        # Save to incidents table
        save_incident(
            severity    = severity,
            description = message,
            action_taken= "alert sent",
            log_lines   = ""
        )

        print(f"\n  🚨 ALERT [{severity.upper()}]: {message}")
        return f"Alert sent: {alert_msg}"

    except Exception as e:
        return f"Error sending alert: {e}"


@tool
def write_incident_report(report_content: str) -> str:
    """Write a full incident report to disk.
    Input: complete incident report as markdown.
    Call this after handling a critical issue to document what happened."""
    try:
        if len(report_content.strip()) < 30:
            return "Error: report too short"

        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path      = REPORTS_DIR / f"incident_{timestamp}.md"
        path.write_text(report_content, encoding="utf-8")
        return f"Incident report saved: {path.name}"

    except Exception as e:
        return f"Error writing report: {e}"