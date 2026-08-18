"""Phase 4: the Aegis multi-agent finance crew (CrewAI).

Pipeline: financial_analyst -> risk_critic -> notifier (sequential).
This replaces the single Phase-1 `find_leaks()` call with a collaborating team,
where the Phase-1 detectors are exposed as tools (see aegis/crew/tools.py).
"""
from __future__ import annotations

from crewai import Agent, Crew, Process, Task
from crewai.agents.agent_builder.base_agent import BaseAgent
from crewai.project import CrewBase, agent, crew, task
from pydantic import BaseModel, Field

from aegis.crew.guardrails import savings_total_guardrail
from aegis.crew.tools import query_transactions, scan_transactions, send_notification


class CrewFinding(BaseModel):
    title: str
    detail: str
    monthly_impact: float = Field(default=0.0)
    evidence: list[str] = Field(default_factory=list)


class FindingsReport(BaseModel):
    findings: list[CrewFinding]


@CrewBase
class FinanceCrew:
    """Aegis finance crew: analyst -> critic -> notifier."""

    agents: list[BaseAgent]
    tasks: list[Task]

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    @agent
    def financial_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config["financial_analyst"],  # type: ignore[index]
            tools=[scan_transactions, query_transactions],
            verbose=True,
        )

    @agent
    def risk_critic(self) -> Agent:
        return Agent(
            config=self.agents_config["risk_critic"],  # type: ignore[index]
            tools=[query_transactions],
            verbose=True,
        )

    @agent
    def notifier(self) -> Agent:
        return Agent(
            config=self.agents_config["notifier"],  # type: ignore[index]
            tools=[send_notification],
            verbose=True,
        )

    @task
    def analyze_finances(self) -> Task:
        return Task(
            config=self.tasks_config["analyze_finances"],  # type: ignore[index]
            output_pydantic=FindingsReport,
        )

    @task
    def review_findings(self) -> Task:
        return Task(
            config=self.tasks_config["review_findings"],  # type: ignore[index]
            output_pydantic=FindingsReport,
        )

    @task
    def notify_user(self) -> Task:
        return Task(
            config=self.tasks_config["notify_user"],  # type: ignore[index]
            guardrail=savings_total_guardrail,
            guardrail_max_retries=3,
        )

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            memory=True,
            verbose=True,
        )
