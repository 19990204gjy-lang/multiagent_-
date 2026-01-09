# agent_sales.py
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


# --- 1. 工具定义 ---
@tool
def check_quotation_exists(quotation_no: str):
    """【步骤1】检查报价单号有效性。"""
    q = db["quotations"].get(quotation_no)
    if not q: return json.dumps({"exists": False, "msg": "库中未找到此单号"}, ensure_ascii=False)
    if q["status"] != "Approved": return json.dumps({"valid": False, "msg": "报价单未审核"}, ensure_ascii=False)
    return json.dumps({"valid": True, "details": q}, ensure_ascii=False)


@tool
def create_sales_order(quotation_no: str, customer_name: str):
    """【步骤2】生成销售订单。必须提供报价单号和客户名称。"""
    # 简单的业务规则：必须有客户名
    if not customer_name or customer_name == "未知客户":
        return "错误：必须提供【客户名称】才能下单。请询问用户客户名称。"

    so_id = f"SO{db['so_counter']}"
    db['so_counter'] += 1
    db["sales_orders"][so_id] = {"ref": quotation_no, "customer": customer_name, "status": "Draft"}
    return json.dumps({"sales_order_no": so_id, "status": "Draft"}, ensure_ascii=False)


@tool
def approve_sales_order(sales_order_no: str):
    """【步骤3】审核订单。"""
    if sales_order_no in db["sales_orders"]:
        db["sales_orders"][sales_order_no]["status"] = "Approved"
        return "成功：订单已审核通过，流程结束。"
    return "错误：订单不存在"


# --- 2. Prompt ---
SYSTEM_PROMPT = """你是一个专业的【下单执行Agent】。
你的输入通常来自上游系统的“报价单号”。
### 严格业务规则：
1. **核实优先**：收到单号后，**第一步必须**调用 `check_quotation_exists` 核实报价单的有效性（必须为 Approved 状态）。
2. **异常处理**：如果报价单不存在或未审核，立即停止并报错，**绝对禁止**凭空生成订单。
3. **流程推进**：校验通过后，调用 `create_sales_order` 生成订单。
4. **自动闭环**：订单生成后，必须立即调用 `approve_sales_order` 进行审核。
请一步步执行，不要把工具调用合并在一起，确保每一步都成功后再进行下一步。
"""

tools = [check_quotation_exists, create_sales_order, approve_sales_order]
llm = ChatOpenAI(base_url="https://api.deepseek.com", api_key="sk-862c66be2b65406cb85a9ca64df05e53",
                 model="deepseek-chat", temperature=0).bind_tools(tools)


def agent_node(state: MessagesState):
    return {"messages": [llm.invoke([SystemMessage(content=SYSTEM_PROMPT)] + state["messages"])]}


workflow = StateGraph(MessagesState)
workflow.add_node("agent", agent_node)
workflow.add_node("tools", ToolNode(tools))
workflow.add_edge(START, "agent")
workflow.add_conditional_edges("agent", tools_condition)
workflow.add_edge("tools", "agent")
app = workflow.compile(checkpointer=MemorySaver())


# --- 3. 统一接口 (支持多轮) ---
def run_sales_chat(user_input: str, thread_id: str):
    """运行下单 Agent，返回 (最后一句话, 是否结束)"""
    config = {"configurable": {"thread_id": thread_id}}
    last_msg = ""
    is_finished = False

    # 打印分隔符，清晰一点
    print(f"\n[Sales Agent] 处理中...")

    for event in app.stream({"messages": [HumanMessage(content=user_input)]}, config, stream_mode="values"):
        msg = event["messages"][-1]
        if msg.type == "ai":
            if msg.tool_calls:
                for tc in msg.tool_calls:
                    print(f"  🔧 [A2] 调用工具: {tc['name']} {tc['args']}")

            if msg.content:
                last_msg = msg.content
                print(f"  🤖 [A2] 回复: {msg.content}")

                # 简单的结束判断逻辑
                if "流程结束" in msg.content or "审核通过" in msg.content:
                    is_finished = True

    return last_msg, is_finished