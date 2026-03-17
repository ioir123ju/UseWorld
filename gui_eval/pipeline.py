from __future__ import annotations

import logging
import sys
from typing import Sequence

from loguru import logger

from .agents import AgentFactory
from .config import GuiEvalConfig
from .environment import EnvironmentFactory
from .execution import EpisodeRunner, TaskExecutor, TaskResult
from .logging_utils import LoggingContext
from .reporting import ResultAggregator
from .tasks import TaskRepository, TaskSpec


class _InterceptHandler(logging.Handler):
    """Redirect standard logging records into loguru."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame, depth = logging.currentframe(), 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


class GuiEvalPipeline:
    """High-level orchestrator for the GUI evaluation flow."""

    def __init__(
        self,
        config: GuiEvalConfig,
        logging_context: LoggingContext | None = None,
        worker_id: str = "main",
    ) -> None:
        self._config = config
        self._log_context = logging_context or LoggingContext()
        self._worker_id = worker_id
        self._logger = logger.bind(component="gui_eval.pipeline", worker=worker_id)

    # -- Helpers -----------------------------------------------------------
    @property
    def log_context(self) -> LoggingContext:
        return self._log_context

    def set_stage(self, stage: str) -> None:
        self._log_context.set_stage(stage)

    # -- Step builders -----------------------------------------------------
    def configure_logging(self) -> None:
        self._log_context.set_stage("LOGGING")
        logger.remove()
        logger.configure(extra={"worker": self._worker_id})

        def _filter(record):
            self._log_context.patch_record(record)
            return True

        logger.add(
            sys.stdout,
            level=self._config.log_level,
            format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<yellow>{extra[worker]:<8}</yellow> | "
            "<blue>{extra[stage]:<14}</blue> | "
            "<magenta>{extra[task]}</magenta> | "
            "<yellow>{extra[step]:<5}</yellow> | "
            "<level>{level}</level> | "
            "<cyan>{file}:{line}</cyan> | "
            "<cyan>{function}</cyan> - "
            "<level>{message}</level>",
            colorize=True,
            enqueue=True,
            backtrace=False,
            diagnose=False,
            filter=_filter,
        )
        logging.basicConfig(handlers=[_InterceptHandler()], level=0, force=True)
        self._logger.info(f"Logging configured at {self._config.log_level} level")

    def load_tasks(self) -> Sequence[TaskSpec]:
        self._log_context.set_stage("LOAD_TASKS")
        tasks = TaskRepository(self._config).load()
        self._logger.info("Loaded %d tasks", len(tasks))
        return tasks

    def build_environment(self):
        self._log_context.set_stage("BUILD_ENV")
        env = EnvironmentFactory(self._config).create()
        self._logger.info(f"Environment created for provider {self._config.provider_name}")
        return env

    def build_agent(self, env):
        self._log_context.set_stage("BUILD_AGENT")
        agent = AgentFactory(self._config).create(env)
        self._logger.info(f"Agent {self._config.agent_profile} created")
        return agent

    def build_runner(self) -> TaskExecutor:
        self._log_context.set_stage("BUILD_RUNNER")
        return TaskExecutor(EpisodeRunner(self._config, self._log_context), self._log_context)

    def execute(self, executor: TaskExecutor, tasks: Sequence[TaskSpec], agent, env) -> Sequence[TaskResult]:
        self._log_context.set_stage("LOADING")
        self._logger.info("Starting execution across %d tasks", len(tasks))
        results = executor.execute(tasks, agent=agent, env=env)
        self._log_context.clear_task_info()
        self._log_context.clear_step_info()
        self._logger.info("Execution complete")
        return results

    def summarize(self, results: Sequence[TaskResult]) -> None:
        self._log_context.set_stage("SUMMARY")
        ResultAggregator(self._config).write(results)
        self._logger.info("Results aggregated to summary file")

    def cleanup(self, env) -> None:
        self._log_context.set_stage("CLEANUP")
        if env:
            env.close()
            self._logger.info("Environment closed")


