from __future__ import annotations

import datetime
import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence

from lib_results_logger import log_task_completion

from .config import GuiEvalConfig
from .logging_utils import LoggingContext
from .tasks import TaskSpec

logger = logging.getLogger("desktopenv.experiment")


@dataclass
class TaskResult:
    domain: str
    example_id: str
    score: float
    result_dir: Path


class EpisodeRunner:
    """Executes a single task episode inside one environment."""

    def __init__(self, config: GuiEvalConfig, log_context: LoggingContext) -> None:
        self._config = config
        self._log_context = log_context

    def run(self, agent, env, task: TaskSpec) -> TaskResult:
        example = task.payload
        example_result_dir = self._build_result_dir(task)
        os.makedirs(example_result_dir, exist_ok=True)
        runtime_logger = self._setup_logger(example, example_result_dir, task.example_id)

        env.reset(task_config=example)
        try:
            agent.reset(runtime_logger, vm_ip=env.vm_ip)
        except Exception:
            agent.reset(vm_ip=env.vm_ip)

        time.sleep(10)  # wait for environment readiness
        obs = env._get_obs()
        done = False
        step_idx = 0
        env.controller.start_recording()
        self._log_context.set_stage("STEP_LOOP")

        while not done and step_idx < self._config.max_steps:
            response, actions = agent.predict(task.instruction, obs)
            for action in actions:
                action_timestamp = datetime.datetime.now().strftime("%Y%m%d@%H%M%S%f")
                self._log_context.set_step_info(step_idx + 1, self._config.max_steps)
                logger.info("Step %d: %s", step_idx + 1, action)
                obs, reward, done, info = env.step(action, self._config.sleep_after_execution)

                logger.info("Reward: %.2f", reward)
                logger.info("Done: %s", done)
                screenshot_path = os.path.join(
                    example_result_dir, f"step_{step_idx + 1}_{action_timestamp}.png"
                )
                with open(screenshot_path, "wb") as fh:
                    fh.write(obs["screenshot"])

                traj_path = os.path.join(example_result_dir, "traj.jsonl")
                with open(traj_path, "a", encoding="utf-8") as fh:
                    fh.write(
                        json.dumps(
                            {
                                "step_num": step_idx + 1,
                                "action_timestamp": action_timestamp,
                                "action": action,
                                "response": response,
                                "reward": reward,
                                "done": done,
                                "info": info,
                                "screenshot_file": os.path.basename(screenshot_path),
                            }
                        )
                    )
                    fh.write("\n")
                if done:
                    logger.info("The episode is done.")
                    break
            step_idx += 1

        time.sleep(10)
        try:
            score = env.evaluate()
        except Exception as e:
            logger.error(f"Error during evaluation: {e}", exc_info=True)
            score = 0.0
        logger.info("Result: %.2f", score)
        result_file = os.path.join(example_result_dir, "result.txt")
        with open(result_file, "w", encoding="utf-8") as fh:
            fh.write(f"{score}\n")

        log_task_completion(example, score, example_result_dir, self._config)
        env.controller.end_recording(os.path.join(example_result_dir, "recording.mp4"))
        self._log_context.set_step_info(None)
        self._log_context.set_stage("TASK_ACTIVE")
        time.sleep(1000000000)
        return TaskResult(task.domain, task.example_id, score, example_result_dir)

    def _build_result_dir(self, task: TaskSpec) -> Path:
        return Path(self._config.result_dir) / self._config.action_space / self._config.observation_type / self._config.agent_profile / task.domain / task.example_id

    def _setup_logger(self, example: dict, example_result_dir: Path, fallback_id: str):
        logger_id = example.get("id", fallback_id)
        runtime_logger = logging.getLogger(f"desktopenv.example.{logger_id}")
        runtime_logger.setLevel(logging.DEBUG)
        handler = logging.FileHandler(os.path.join(example_result_dir, "runtime.log"))
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(filename)s:%(funcName)s:%(lineno)d | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        runtime_logger.handlers.clear()
        runtime_logger.addHandler(handler)
        return runtime_logger


class TaskExecutor:
    """Executes a batch of tasks sequentially."""

    def __init__(self, runner: EpisodeRunner, log_context: LoggingContext) -> None:
        self._runner = runner
        self._log_context = log_context

    def execute(self, tasks: Sequence[TaskSpec], agent, env) -> List[TaskResult]:
        results: List[TaskResult] = []
        for index, task in enumerate(tasks, start=1):
            self._log_context.set_task_info(task.example_id, index, len(tasks))
            self._log_context.set_stage("TASK_ACTIVE")
            result = self._runner.run(agent=agent, env=env, task=task)
            self._log_context.clear_task_info()
            self._log_context.set_step_info(None)
            self._log_context.set_stage("LOADING")
            results.append(result)
        return results

