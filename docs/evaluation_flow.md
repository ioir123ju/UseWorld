## OSWorld 评估框架概览

```mermaid
graph LR
    subgraph Data["任务与配置"]
        A["evaluation_examples<br/>任务 JSON"]
        B["trajectories<br/>演示/参考"]
    end

    subgraph Host["Host 控制面"]
        C["run.py / run_multienv*.py<br/>任务解析与调度"]
        D["PromptAgent & 自定义 Agent<br/>LLM/规划"]
        E["lib_run_single.py<br/>单任务执行"]
        F["lib_results_logger.py<br/>结果记录"]
        G["monitor / show_result<br/>监控与可视化"]
    end

    subgraph Env["执行环境"]
        H["DesktopEnv<br/>reset/step/evaluate"]
        I["Providers<br/>Docker / AWS / Azure / GCP / Aliyun / Volcengine"]
        J["VM 镜像 (.qcow2 / AMI)<br/>预装应用+快照"]
    end

    subgraph Outputs["结果产物"]
        K["results/{action}/{obs}/{model}/{domain}/{task}<br/>截图/轨迹/录屏"]
        L["results/summary/results.json<br/>任务级日志"]
    end

    A --> C
    B --> C
    C --> D
    D --> E
    E --> H
    H --> I
    I --> J
    H --> E
    E --> F
    F --> L
    H --> K
    K --> G
    L --> G
```

## 端到端评估流程

```mermaid
flowchart TB
    startNode([开始]) --> cfg["准备环境<br/>- 安装依赖<br/>- 设置 Provider (VM/Docker/AWS)<br/>- 下载 VM 镜像与任务数据"]
    cfg --> runArgs["设定运行参数<br/>run_multienv*.py<br/>--model / --num_envs / --provider 等"]
    runArgs --> loadTasks["加载 test_all_meta<br/>按 domain 过滤 & 分发任务队列"]
    loadTasks --> spawn["启动多进程<br/>每个进程创建 DesktopEnv + Agent"]
    spawn --> resetEnv["env.reset(task_config)<br/>setup_controller 按 config 初始化<br/>必要时切换代理/快照"]
    resetEnv --> loop{{执行步骤循环}}
    loop -->|agent.predict| actions["LLM 输出 action 序列"]
    actions --> stepEnv["env.step(action)<br/>控制器驱动真实 GUI"]
    stepEnv --> logStep["记录截图/轨迹 + reward/done"]
    logStep --> loop
    loop -->|完成/超步数| eval["env.evaluate()<br/>根据 evaluator metric 产出得分"]
    eval --> persist["写入 result.txt / traj.jsonl / recording.mp4<br/>log_task_completion -> results/summary/results.json"]
    persist --> monitor["可选：show_result.py / monitor Web 展示统计与轨迹"]
    monitor --> nextTask{{还有任务?}}
    nextTask -->|是| resetEnv
    nextTask -->|否| endNode([结束])
```

## CoAct 多代理流程

```mermaid
flowchart TB
    startCoact([开始]) --> cfgCoact["加载任务配置<br/>test_all_meta -> (domain, id, cfg) 队列"]
    cfgCoact --> pool["multiprocessing.Pool/num_envs<br/>为每个任务派发 worker"]
    pool --> worker["worker task<br/>process_task(domain, ex_id, cfg)"]
    worker --> setupAgent["构建 LLMConfig / OrchestratorAgent<br/>以及 OrchestratorUserProxyAgent"]
    setupAgent --> envInit["orchestrator_proxy.reset(task_config)<br/>内部创建 DesktopEnv & 连接 provider"]
    envInit --> startChat["抓取初始截图 + initiate_chat()<br/>Orchestrator 获取截图与指令"]
    startChat --> decision{{Orchestrator 规划<br/>选择 GUI Operator 或 Coding Agent}}
    decision -->|GUI| guiCall["调用 GUI Agent<br/>有限步交互 -> 输出截图、描述"]
    decision -->|Coding| codeCall["调用 Coding Agent<br/>执行 Python/Bash 修改文件/系统"]
    guiCall --> collect["收集输出/截图，写入 history_save_dir"]
    codeCall --> collect
    collect --> checkEnd{"达到终止条件?<br/>INFEASIBLE / max_turns"}
    checkEnd -->|否| decision
    checkEnd -->|是| evaluateCoact["统计 GUI/Coding 步数<br/>env.evaluate() -> result.txt"]
    evaluateCoact --> cleanup["保存 chat_history / result<br/>关闭 DesktopEnv"]
    cleanup --> endCoact([结束])
```

