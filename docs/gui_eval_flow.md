# GUI+MCP 评估框架流程

## 框架概览

```mermaid
graph TB
    subgraph Config["配置层"]
        A["config/gui_eval.yaml<br/>配置文件"]
        B["GuiEvalConfig<br/>配置对象"]
    end
    
    subgraph Main["主进程 (run_gui_eval.py)"]
        C["build_config()<br/>构建配置"]
        D["configure_root_logging()<br/>配置日志"]
        E["TaskRepository.load()<br/>加载任务列表"]
        F["initialize_queues()<br/>初始化任务/结果队列"]
        G["start_workers()<br/>启动工作进程"]
        H["collect_results()<br/>收集结果"]
        I["order_results()<br/>排序结果"]
        J["ResultAggregator.write()<br/>写入汇总"]
        K["shutdown_osworld_containers()<br/>清理容器"]
    end
    
    subgraph Worker["工作进程 (每个 Worker)"]
        L["GuiEvalPipeline<br/>管道编排器"]
        M["configure_logging()<br/>配置日志"]
        N["build_environment()<br/>构建环境"]
        O["build_agent()<br/>构建Agent"]
        P["build_runner()<br/>构建执行器"]
        Q["execute()<br/>执行任务"]
        R["cleanup()<br/>清理资源"]
    end
    
    subgraph Execution["任务执行层"]
        S["EpisodeRunner.run()<br/>单任务执行"]
        T["env.reset()<br/>重置环境"]
        U["agent.reset()<br/>重置Agent"]
        V["agent.predict()<br/>Agent预测"]
        W["env.step()<br/>环境执行"]
        X["env.evaluate()<br/>评估结果"]
    end
    
    subgraph Components["组件层"]
        Y["EnvironmentFactory<br/>环境工厂"]
        Z["AgentFactory<br/>Agent工厂"]
        AA["TaskExecutor<br/>任务执行器"]
        AB["DesktopEnv<br/>桌面环境"]
        AC["BaseVisionAgent<br/>基础Agent"]
        AD["MCPRegistry<br/>MCP工具注册表"]
    end
    
    subgraph Output["输出层"]
        AE["results/{run_id}/{action}/{obs}/{agent}/{domain}/{task}<br/>截图/轨迹/录屏"]
        AF["results/{run_id}/summary/results.json<br/>汇总结果"]
    end
    
    A --> C
    C --> B
    B --> D
    B --> E
    E --> F
    F --> G
    G --> L
    L --> M
    M --> N
    N --> O
    O --> P
    P --> Q
    Q --> S
    S --> T
    T --> U
    U --> V
    V --> W
    W --> S
    S --> X
    X --> H
    H --> I
    I --> J
    J --> K
    
    N --> Y
    Y --> AB
    O --> Z
    Z --> AC
    AC --> AD
    P --> AA
    AA --> S
    
    S --> AE
    J --> AF
    Q --> R
```

## 详细执行流程

```mermaid
flowchart TB
    start([开始]) --> buildCfg["build_config()<br/>从 YAML 加载配置"]
    buildCfg --> configLog["configure_root_logging()<br/>配置主进程日志"]
    configLog --> loadTasks["TaskRepository.load()<br/>读取 task_meta_path<br/>解析 domains<br/>加载任务 JSON"]
    loadTasks --> initQueues["initialize_queues()<br/>创建任务队列<br/>创建结果队列<br/>填充任务到队列"]
    initQueues --> startWorkers["start_workers()<br/>启动 N 个工作进程"]
    
    startWorkers --> workerLoop["工作进程循环"]
    
    subgraph WorkerProcess["工作进程内部"]
        workerLoop --> workerLog["configure_logging()<br/>配置工作进程日志"]
        workerLog --> buildEnv["build_environment()<br/>EnvironmentFactory.create()<br/>创建 DesktopEnv"]
        buildEnv --> buildAgent["build_agent()<br/>AgentFactory.create()<br/>创建 Agent<br/>可选加载 MCP 工具"]
        buildAgent --> buildRunner["build_runner()<br/>创建 TaskExecutor<br/>创建 EpisodeRunner"]
        buildRunner --> taskLoop["任务循环<br/>从队列获取任务"]
        
        taskLoop --> resetEnv["env.reset(task_config)<br/>重置环境到任务状态"]
        resetEnv --> resetAgent["agent.reset()<br/>重置 Agent 状态"]
        resetAgent --> stepLoop["步骤循环<br/>max_steps 次"]
        
        stepLoop --> predict["agent.predict(instruction, obs)<br/>Agent 预测动作<br/>可能调用 MCP 工具"]
        predict --> step["env.step(action)<br/>执行动作<br/>获取新观察"]
        step --> logStep["记录截图/轨迹<br/>保存到 result_dir"]
        logStep --> checkDone{是否完成?}
        checkDone -->|否| stepLoop
        checkDone -->|是| evaluate["env.evaluate()<br/>评估任务完成度"]
        evaluate --> saveResult["保存 result.txt<br/>log_task_completion()<br/>结束录屏"]
        saveResult --> putResult["结果放入结果队列"]
        putResult --> taskLoop
    end
    
    workerLoop --> collectResults["collect_results()<br/>从结果队列收集<br/>等待所有 Worker 完成"]
    collectResults --> orderResults["order_results()<br/>按原始任务顺序排序"]
    orderResults --> aggregate["ResultAggregator.write()<br/>写入汇总 JSON"]
    aggregate --> cleanup["shutdown_osworld_containers()<br/>清理 Docker 容器"]
    cleanup --> end([结束])
```

## MCP 工具集成流程

```mermaid
flowchart LR
    subgraph MCPInit["MCP 初始化"]
        A["mcp_server/registry.json<br/>MCP 服务器配置"]
        B["MCPRegistry<br/>加载并初始化"]
        C["MCPServerClient<br/>连接 MCP 服务器"]
        D["获取 tools/resources/prompts"]
    end
    
    subgraph AgentInit["Agent 初始化"]
        E["BaseVisionAgent.__init__()<br/>enable_mcp_tools=True"]
        F["_load_mcp_servers()<br/>加载 MCP 服务器列表"]
        G["子类实现<br/>_convert_mcp_tool()<br/>转换为 Agent 格式"]
        H["添加到 tools_def<br/>命名: mcp::{server}::{tool}"]
    end
    
    subgraph Execution["执行阶段"]
        I["agent.predict()<br/>LLM 生成工具调用"]
        J["解析工具调用<br/>name: mcp::local_adder::add_numbers"]
        K["提取 server/tool<br/>local_adder / add_numbers"]
        L["MCPRegistry.call_tool()<br/>执行 MCP 工具"]
        M["返回结果<br/>text + structured"]
    end
    
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    I --> J
    J --> K
    K --> L
    L --> M
```

## 组件关系图

```mermaid
classDiagram
    class GuiEvalConfig {
        +task_meta_path: str
        +provider_name: str
        +agent_profile: str
        +max_steps: int
        +worker_count: int
    }
    
    class TaskRepository {
        +load() List[TaskSpec]
    }
    
    class TaskSpec {
        +domain: str
        +example_id: str
        +payload: dict
        +instruction: str
    }
    
    class GuiEvalPipeline {
        +configure_logging()
        +build_environment()
        +build_agent()
        +build_runner()
        +execute()
        +cleanup()
    }
    
    class EnvironmentFactory {
        +create() DesktopEnv
    }
    
    class AgentFactory {
        +create() Agent
    }
    
    class EpisodeRunner {
        +run() TaskResult
    }
    
    class TaskExecutor {
        +execute() List[TaskResult]
    }
    
    class DesktopEnv {
        +reset()
        +step()
        +evaluate()
    }
    
    class BaseVisionAgent {
        +predict()
        +reset()
        +_load_mcp_servers()
    }
    
    class MCPRegistry {
        +list_servers()
        +call_tool()
    }
    
    class ResultAggregator {
        +write()
    }
    
    GuiEvalConfig --> TaskRepository
    GuiEvalConfig --> GuiEvalPipeline
    TaskRepository --> TaskSpec
    GuiEvalPipeline --> EnvironmentFactory
    GuiEvalPipeline --> AgentFactory
    GuiEvalPipeline --> TaskExecutor
    EnvironmentFactory --> DesktopEnv
    AgentFactory --> BaseVisionAgent
    BaseVisionAgent --> MCPRegistry
    TaskExecutor --> EpisodeRunner
    EpisodeRunner --> DesktopEnv
    EpisodeRunner --> BaseVisionAgent
    GuiEvalPipeline --> ResultAggregator
```

## 数据流图

```mermaid
flowchart LR
    subgraph Input["输入"]
        A["config/gui_eval.yaml"]
        B["evaluation_examples/test_all.json"]
        C["evaluation_examples/examples/{domain}/{id}.json"]
        D["mcp_server/registry.json"]
    end
    
    subgraph Processing["处理"]
        E["GuiEvalConfig"]
        F["TaskSpec[]"]
        G["DesktopEnv"]
        H["Agent + MCP Tools"]
        I["TaskResult[]"]
    end
    
    subgraph Output["输出"]
        J["results/{run_id}/{action}/{obs}/{agent}/{domain}/{task}/<br/>- step_*.png<br/>- traj.jsonl<br/>- result.txt<br/>- recording.mp4<br/>- runtime.log"]
        K["results/{run_id}/summary/results.json"]
    end
    
    A --> E
    B --> F
    C --> F
    D --> H
    E --> G
    E --> H
    F --> I
    G --> I
    H --> I
    I --> J
    I --> K
```





