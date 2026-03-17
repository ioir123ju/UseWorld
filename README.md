# UseWorld 🌏

本项目是基于 [OSWorld](https://github.com/xlang-ai/OSWorld) 整理的集成环境，旨在简化多模态智能体在桌面环境中的评估与测试。
创建了新的任务和评估流程，可以评估MCP+GUI能力，可以添加mcp。任务只完成了evaluation_examples/examples/mcp_finance和evaluation_examples/examples/mcp_hr

---

## 💾 安装

使用以下命令克隆本项目并安装依赖：

```bash
git clone https://github.com/ioir123ju/UseWorld.git
cd UseWorld
pip install -r requirements.txt
```

---

## 🚀 快速开始

本项目已经集成了环境管理，**无需手动启动虚拟机**。直接运行以下命令即可自动启动环境并开始评估：

```bash
python run_gui_eval.py
```

---

## 🧪 任务配置

如果需要修改或选择要执行的任务，请编辑以下配置文件：

*   **配置文件路径**: `evaluation_examples/test_mcp_demo.json`
*   在该文件中，您可以定义和选择具体的测试案例并调整任务参数。

---

## 📄 引用

如果您使用了本环境，请考虑引用原作者的工作：

```
@misc{OSWorld,
      title={OSWorld: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments}, 
      author={Tianbao Xie and Danyang Zhang and Jixuan Chen and Xiaochuan Li and Siheng Zhao and Ruisheng Cao and Toh Jing Hua and Zhoujun Cheng and Dongchan Shin and Fangyu Lei and Yitao Liu and Yiheng Xu and Shuyan Zhou and Silvio Savarese and Caiming Xiong and Victor Zhong and Tao Yu},
      year={2024},
      eprint={2404.07972},
      archivePrefix={arXiv},
      primaryClass={cs.AI}
}
```
