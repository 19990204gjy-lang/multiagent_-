import json
import re
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, MessagesState, START
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver
import database

db = database.get_db()


# ==========================================
# 1. 工具定义 (把注册工具加回来了！)
# ==========================================
@tool
def check_db_existence(customer_id: str, product_id: str = None):
    """【前置依赖】验证客户ID和产品ID在数据库中是否真实存在。"""
    c_data = db["customers"].get(customer_id)
    p_data = db["products"].get(product_id)

    # 构建返回信息
    result = {
        "customer_status": "存在" if c_data else "不存在",
        "product_status": "存在" if p_data else "不存在",
        "customer_detail": c_data,
        "product_detail": p_data
    }
    return json.dumps(result, ensure_ascii=False)


@tool
def register_new_customer(customer_id: str, name: str):
    """【异常处理】当check_db_existence发现客户不存在时，调用此工具注册新客户。"""
    # 简单的写入模拟数据库
    db["customers"][customer_id] = {"name": name, "status": "active"}
    return f"成功：客户 {customer_id} ({name}) 已注册入库，现在可以进行报价了。"


@tool
def submit_quotation_draft(customer_id: str, product_id: str, quantity: int = 1):
    """【核心动作】生成报价单草稿。"""
    # 双重检查：如果还没注册就强行报价，这里会报错或者生成无效单
    if customer_id not in db["customers"]:
        return "错误：客户ID不存在，请先注册用户。"

    q_id = f"Q{db['q_counter']}"
    db['q_counter'] += 1

    p = db["products"].get(product_id)
    # 容错：如果产品也没有，给个默认价
    unit_price = p["unit_price"] if p else 0
    total = unit_price * quantity

    db["quotations"][q_id] = {
        "status": "Draft",
        "customer_id": customer_id,
        "customer_name": db["customers"][customer_id]["name"],  # 记录名字方便后续
        "product_id": product_id,
        "total_amount": total
    }
    return json.dumps({"quotation_no": q_id, "status": "Draft", "total_amount": total, "msg": "草稿已生成"},
                      ensure_ascii=False)


@tool
def approve_quotation_final(quotation_no: str):
    """【流程收尾】审核报价单。"""
    if quotation_no in db["quotations"]:
        db["quotations"][quotation_no]["status"] = "Approved"
        return "成功：报价单已审核通过 (Approved)。流程结束。"
    return "错误：单号不存在"


# ==========================================
# 2. 定义 Prompt (逻辑变灵活了)
# ==========================================
SYSTEM_PROMPT = """你是一个报价专家。目标是协助用户完成【报价单的创建与审核】。

### 核心业务逻辑：
1. **验证优先**：拿到 ID 后，必须先调用 `check_db_existence`。
2. **灵活处理缺失**：
   - 如果 `check_db_existence` 返回客户不存在：**不要直接放弃**！
   - 你应该主动提取用户的意图，调用 `register_new_customer` 进行注册。
   - 注册成功后，继续执行报价流程。
3. **闭环原则**：生成草稿后，必须立即调用 `approve_quotation_final` 审核。

### ⚠️ 最终交付
当流程结束（报价单已 Approved）时，输出包含 JSON 的结果：
{
  "客户": "客户姓名（ID）",
  "价格": "总计 X 元",
  "报价单号": "Qxxxx",
  "报价单审核": "已审核通过"
}
"""

# 🔥 记得把 register_new_customer 放进列表！
tools = [check_db_existence, register_new_customer, submit_quotation_draft, approve_quotation_final]

llm = ChatOpenAI(
    base_url="https://api.deepseek.com",
    api_key="sk-862c66be2b65406cb85a9ca64df05e53",
    model="deepseek-chat",
    temperature=0
).bind_tools(tools)


def agent_node(state: MessagesState):
    return {"messages": [llm.invoke([SystemMessage(content=SYSTEM_PROMPT)] + state["messages"])]}


workflow = StateGraph(MessagesState)
workflow.add_node("agent", agent_node)
workflow.add_node("tools", ToolNode(tools))
workflow.add_edge(START, "agent")
workflow.add_conditional_edges("agent", tools_condition)
workflow.add_edge("tools", "agent")
app = workflow.compile(checkpointer=MemorySaver())


# ==========================================
# 3. 接口函数 (保持双返回值适配 Main)
# ==========================================
def run_quotation_service(user_input: str, thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    final_json = None
    last_response_text = ""

    print(f"\n[Agent 1] 正在处理需求: {user_input}")

    for event in app.stream({"messages": [HumanMessage(content=user_input)]}, config, stream_mode="values"):
        msg = event["messages"][-1]
        if msg.type == "ai":
            if msg.tool_calls:
                for tc in msg.tool_calls:
                    print(f"  🔧 [A1] 调用工具: {tc['name']} {tc['args']}")

            if msg.content:
                last_response_text = msg.content
                print(f"  🗣️ [A1] 回复: {msg.content}")

                try:
                    match = re.search(r'(\{.*\})', msg.content, re.DOTALL)
                    if match:
                        print("  🎁 [A1] 捕获到最终 JSON")
                        final_json = json.loads(match.group(1))
                except:
                    pass

    return last_response_text, final_json