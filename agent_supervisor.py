# agent_supervisor.py
from typing import Literal, List
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder  # <--- 新增
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.messages import BaseMessage


# 1. 定义结构
class RouteDecision(BaseModel):
    next_agent: Literal["quotation_agent", "sales_agent", "unknown"] = Field(
        ..., description="根据对话历史和用户当前输入，选择下一个智能体。"
    )


llm = ChatOpenAI(
    base_url="https://api.deepseek.com",
    api_key="sk-862c66be2b65406cb85a9ca64df05e53",
    model="deepseek-chat",
    temperature=0
)
parser = PydanticOutputParser(pydantic_object=RouteDecision)

# 2. 修改 Prompt，加入 history 占位符
system_template = """你是一个智能客服路由系统。
请阅读【对话历史】和【用户当前输入】，判断应该将任务交给哪个部门。

- 涉及查价、买东西、新建报价 -> [quotation_agent]
- 涉及下单、审核订单、已有报价单号(Qxxxx) -> [sales_agent]
- 如果用户在补充上一步的信息（如补充客户名），请继续保持在当前部门。

JSON格式要求：
{format_instructions}
"""

prompt = ChatPromptTemplate.from_messages([
    ("system", system_template),
    ("placeholder", "{history}"),  # <--- 这里会填入历史记录
    ("human", "{input}"),
])

router_chain = prompt | llm | parser


def classify_intent(user_input: str, chat_history: List[BaseMessage]) -> str:
    """接收用户输入 + 历史记录"""
    print(f"🤔 [Supervisor] 回顾历史({len(chat_history)}条)并分析意图: '{user_input}' ...")
    try:
        # 截取最近 5 条历史，避免 token 浪费
        recent_history = chat_history[-5:] if len(chat_history) > 5 else chat_history

        decision = router_chain.invoke({
            "input": user_input,
            "history": recent_history,
            "format_instructions": parser.get_format_instructions()
        })
        print(f"👉 [Supervisor] 判定路由指向 -> {decision.next_agent}")
        return decision.next_agent
    except Exception as e:
        print(f"⚠️ [Supervisor] 路由分析失败: {e}")
        return "unknown"