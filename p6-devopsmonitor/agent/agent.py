import os
from langchain_groq import ChatGroq
from langchain.agents import AgentExecutor, create_react_agent
from langchain import hub

from agent.tools_infra import (analyse_log_chunk, trigger_jenkins_job,
                                restart_docker_container, send_alert,
                                write_incident_report)
from agent.prompts import SYSTEM_PROMPT


def build_monitor_agent() -> AgentExecutor:
    llm = ChatGroq(
        model   = "llama-3.3-70b-versatile",
        api_key = os.environ["GROQ_API_KEY"],
        temperature = 0,
    )

    tools = [
        analyse_log_chunk, send_alert,
        trigger_jenkins_job, restart_docker_container,
        write_incident_report
    ]

    prompt   = hub.pull("hwchase17/react")
    agent    = create_react_agent(llm, tools, prompt)

    return AgentExecutor(
        agent               = agent,
        tools               = tools,
        verbose             = True,
        max_iterations      = 12,
        handle_parsing_errors = True,
    )


def analyse_logs(log_text: str) -> str:
    """Run the monitoring agent on a chunk of log text."""
    executor = build_monitor_agent()
    result   = executor.invoke({
        "input": f"""Analyse these log lines, detect all issues, 
send appropriate alerts, trigger remediation if needed, 
and write an incident report if any critical issues are found.

Log lines:
{log_text}"""
    })
    return result["output"]