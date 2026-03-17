from __future__ import annotations

import multiprocessing as mp
import os
import sys
from typing import List, Sequence

from loguru import logger

from gui_eval.config import GuiEvalConfig, build_default_config
from gui_eval.execution import TaskResult
from gui_eval.pipeline import GuiEvalPipeline
from gui_eval.reporting import ResultAggregator
from gui_eval.tasks import TaskRepository, TaskSpec



def build_config() -> GuiEvalConfig:
    """
    Construct the configuration for this run.

    Modify this helper (or call `GuiEvalConfig(...)` manually) if you prefer to
    keep configuration in code instead of environment variables.
    """

    return build_default_config()


def configure_root_logging(config: GuiEvalConfig) -> None:
    logger.remove()
    logger.configure(extra={"worker": "main"})
    logger.add(
        sys.stdout,
        level=config.log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level}</level> | "
        "<yellow>{extra[worker]}</yellow> | <cyan>{file}:{line}</cyan> | "
        "<cyan>{function}</cyan> - <level>{message}</level>",
        colorize=True,
        enqueue=True,
        backtrace=False,
        diagnose=False,
    )


def _worker_process(
    config: GuiEvalConfig, worker_id: int, task_queue: mp.Queue, result_queue: mp.Queue
) -> None:
    pipeline = GuiEvalPipeline(config, worker_id=f"worker-{worker_id}")
    env = None
    try:
        pipeline.configure_logging()
        env = pipeline.build_environment()
        agent = pipeline.build_agent(env)
        executor = pipeline.build_runner()

        while True:
            task = task_queue.get()
            if task is None:
                break
            try:
                pipeline.set_stage("LOADING")
                task_result = pipeline.execute(executor, [task], agent, env)[0]
                result_queue.put(task_result)
            except KeyboardInterrupt:
                logger.info(f"Worker {worker_id} interrupted, stopping task loop")
                break
            except Exception:
                logger.exception(
                    f"Worker {worker_id} failed on {getattr(task, 'domain', 'unknown')}/"
                    f"{getattr(task, 'example_id', 'unknown')}"
                )
    except KeyboardInterrupt:
        logger.info(f"Worker {worker_id} interrupted during setup")
    except Exception:
        logger.exception(f"Worker {worker_id} crashed")
    finally:
        pipeline.cleanup(env)
        result_queue.put(None)


def initialize_queues(
    ctx: mp.context.BaseContext, tasks: Sequence[TaskSpec], worker_count: int
) -> tuple[mp.Queue, mp.Queue]:
    task_queue: mp.Queue = ctx.Queue()
    result_queue: mp.Queue = ctx.Queue()
    for task in tasks:
        task_queue.put(task)
    for _ in range(worker_count):
        task_queue.put(None)
    return task_queue, result_queue


def start_workers(
    ctx: mp.context.BaseContext,
    worker_count: int,
    config: GuiEvalConfig,
    task_queue: mp.Queue,
    result_queue: mp.Queue,
) -> List[mp.Process]:
    workers: List[mp.Process] = []
    for worker_id in range(worker_count):
        proc = ctx.Process(
            target=_worker_process,
            name=f"worker-{worker_id}",
            args=(config, worker_id, task_queue, result_queue),
        )
        proc.start()
        workers.append(proc)
    return workers


def collect_results(result_queue: mp.Queue, worker_count: int) -> List[TaskResult]:
    results: List[TaskResult] = []
    finished_workers = 0
    while finished_workers < worker_count:
        payload = result_queue.get()
        if payload is None:
            finished_workers += 1
        else:
            results.append(payload)
    return results

def cleanup_resources(
    workers: Sequence[mp.Process] | None,
    task_queue: mp.Queue | None,
    result_queue: mp.Queue | None
) -> None:
    # Always try to stop workers
    for proc in workers or []:
        if proc.is_alive():
            proc.terminate()

    # When interrupted, avoid blocking join_thread() on feeder threads;
    # just close the queues so the process can exit quickly.
    if task_queue:
        task_queue.close()
    if result_queue:
        result_queue.close()


def order_results(results: List[TaskResult], tasks: Sequence[TaskSpec]) -> List[TaskResult]:
    order = {(task.domain, task.example_id): index for index, task in enumerate(tasks)}
    return sorted(results, key=lambda item: order.get((item.domain, item.example_id), len(order)))


def shutdown_osworld_containers(config: GuiEvalConfig) -> None:
    """Best-effort cleanup of OSWorld docker containers (main process only)."""
    if config.provider_name != "docker":
        return
    try:
        import docker
    except ImportError:
        logger.warning("Docker SDK not installed, skip container cleanup")
        return

    try:
        client = docker.from_env()
    except docker.errors.DockerException as exc:
        logger.error(f"Unable to connect to Docker daemon: {exc}")
        return

    target_prefix = "happysixd/osworld-docker"
    for container in client.containers.list(all=True):
        tags = container.image.tags or []
        if not any(tag.startswith(target_prefix) for tag in tags):
            continue
        try:
            if container.status == "running":
                logger.info(
                    f"[main] Stopping leftover container {container.name} ({container.short_id})"
                )
                container.stop(timeout=10)
            logger.info(
                f"[main] Removing container {container.name} ({container.short_id})"
            )
            container.remove(force=True)
        except docker.errors.DockerException as exc:
            logger.error(
                f"[main] Failed to stop/remove container {container.name}: {exc}"
            )


def main() -> None:
    config = build_config()

    configure_root_logging(config)

    repository = TaskRepository(config)
    tasks = repository.load()

    if not tasks:
        logger.info("No tasks to execute.")
        return

    worker_count = max(1, min(config.worker_count, len(tasks)))
    logger.info(f"Running {len(tasks)} tasks with {worker_count} worker process(es)")

    ctx = mp.get_context("spawn")
    task_queue: mp.Queue | None = None
    result_queue: mp.Queue | None = None
    workers: List[mp.Process] = []
    results: List[TaskResult] = []
    interrupted = False

    try:
        task_queue, result_queue = initialize_queues(ctx, tasks, worker_count)
        workers = start_workers(ctx, worker_count, config, task_queue, result_queue)
        results = collect_results(result_queue, worker_count)
    except KeyboardInterrupt:
        interrupted = True
        logger.warning("Execution interrupted by user. Cleaning up resources...")
    finally:
        cleanup_resources(workers, task_queue, result_queue)
    if interrupted:
        shutdown_osworld_containers(config)
        exit(1)
    ordered_results = order_results(results, tasks)
    ResultAggregator(config).write(ordered_results)
    shutdown_osworld_containers(config)
if __name__ == "__main__":
    main()
