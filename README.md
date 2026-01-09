# Intelligent Sales Agent System (Agent2)

## 📖 项目简介 | Project Description

这是一个具备**上下文记忆**的智能体系统，专为销售场景设计。它集成了**LangChain**和**LangGraph**，能够通过自然语言与用户交互，自动处理报价和下单流程。

系统包含一个中央**Supervisor**（主管智能体）和两个功能智能体：
1.  **Quotation Agent (报价智能体)**: 负责客户身份验证、注册新客户、查询产品价格并生成报价单草稿。
2.  **Sales Agent (下单智能体)**: 负责验证报价单有效性、创建销售订单并进行自动审核。

系统支持多轮对话、状态保持（Session）、以及智能体之间的自动流转（如报价完成后自动引导下单）。

## 📂 文件架构 | Project Structure

```text
agent2/
├── main.py                # 🚀 项目入口，处理用户输入、会话管理和状态路由
├── agent_supervisor.py    # 🧠 主管智能体，基于历史对话判断用户意图并分发任务
├── agent_quotation.py     # 📝 报价智能体，处理查价、注册、生成报价单逻辑
├── agent_sales.py         # 🛒 下单智能体，处理订单生成和审核逻辑
├── database.py            # 💾 模拟数据库，存储客户、产品、报价单和订单数据
├── requirements.txt       # 📦 项目依赖列表
└── .gitignore             # 🙈 Git 忽略配置
```

## 🔄 项目流程图 | Project Flow Chart

```mermaid
graph TD
    User([👤 用户 User]) <--> Main[🚀 Main Controller]
    
    subgraph "🧠 Routing Layer"
        Main -- "1. 意图识别 (无锁定)" --> Supervisor[🕵️ Supervisor Agent]
        Supervisor -- "返回目标 Agent" --> Main
    end
    
    subgraph "🤖 Agent Layer"
        Main -- "2. 路由/锁定" --> QA[📝 Quotation Agent]
        Main -- "2. 路由/锁定" --> SA[🛒 Sales Agent]
        
        QA -- "3. 报价完成" --> Main
        SA -- "3. 下单完成" --> Main
    end
    
    subgraph "💾 Data Layer (Mock DB)"
        QA <--> DB[(Database)]
        SA <--> DB
    end

    %% 业务流程细节
    QA -.->|Check/Register| DB
    QA -.->|Create Draft| DB
    QA -.->|Approve| DB
    
    SA -.->|Verify Quote| DB
    SA -.->|Create Order| DB
    SA -.->|Approve Order| DB
    
    %% 自动流转
    QA -- "自动触发" --> SA
```

## 🛠️ 安装与运行 | Installation & Usage

### 1. 环境准备
确保已安装 Python 3.10+。

```bash
# 安装依赖
pip install -r requirements.txt
```

### 2. 配置
目前 API Key 硬编码在文件中（演示用），请确保你有访问 DeepSeek API 的权限，或者在代码中修改 `api_key`。

### 3. 运行系统
```bash
python main.py
```

### 4. 操作示例
启动后，你可以尝试以下对话流程：

**场景 1：标准报价下单流程**
1.  `User`: "我想买个电脑，我是强尼银手"
    *   *System*: 识别为报价意图 -> Quotation Agent
    *   *Action*: 查库成功 -> 生成报价单
2.  `User`: "好的，帮我下单吧"
    *   *System*: 识别为下单意图 (或自动流转) -> Sales Agent
    *   *Action*: 校验报价单 -> 生成订单 -> 审核通过

**场景 2：新客户注册**
1.  `User`: "我要买P001，我是V"
    *   *System*: Quotation Agent 发现客户不存在
    *   *Agent*: "V 不存在，是否注册？"
2.  `User`: "是的，帮我注册"
    *   *Agent*: 注册客户 -> 继续报价流程

## 🧩 核心逻辑说明

1.  **状态锁定 (Session Locking)**:
    *   当一个 Agent 开始处理复杂任务（如多轮问询）时，`main.py` 会锁定当前会话给该 Agent，跳过 Supervisor，直到任务结束。
2.  **Supervisor 路由**:
    *   利用 LLM 分析最近 5 条对话历史，精准判断用户意图。
3.  **LangGraph 工作流**:
    *   Agent 内部使用 StateGraph 定义工作流，确保工具调用的严谨性（如：必须先查库再报价）。
