# main.py
import agent_quotation
import agent_sales
import agent_supervisor
import database
from langchain_core.messages import HumanMessage, AIMessage


def main():
    print("🚀 --- 具备【上下文记忆】的智能体系统启动 ---")

    # 1. 全局对话历史 (传给 Supervisor 用)
    global_history = []

    # 2. 会话锁定状态
    # None: 空闲
    # "quotation_agent": 正在报价
    # "sales_agent": 正在下单
    active_agent_id = None

    # 3. 用户的 Session ID (保证 Agent 内部记忆连贯)
    session_id = "user_session_v2"

    while True:
        try:
            user_input = input("\n👤 User: ").strip()
        except EOFError:
            break
        if user_input.lower() in ['q', 'exit']: break
        if not user_input: continue

        # --- A. 状态路由逻辑 ---
        target_agent = None

        if active_agent_id:
            # 如果当前有锁定的 Agent，直接给它，不经过 Supervisor
            print(f"   🔒 [会话锁定] 保持由 {active_agent_id} 接管...")
            target_agent = active_agent_id
        else:
            # 如果空闲，通过 Supervisor + 历史记录进行路由
            target_agent = agent_supervisor.classify_intent(user_input, global_history)

        # 记录用户输入到历史
        global_history.append(HumanMessage(content=user_input))

        # --- B. 执行逻辑 ---
        response_content = ""
        is_done = False

        if target_agent == "quotation_agent":
            # 标记锁定
            active_agent_id = "quotation_agent"
            # 调用 Agent 1
            # 注意：agent_quotation.py 需要稍微改一下返回值适配，或者这里用 try/catch
            # 假设我们用之前版本的 run_quotation_service，它返回 JSON 即为结束
            response_text, result_json = agent_quotation.run_quotation_service(user_input, session_id)

            # 把 Agent 说的“人话”赋值给 response_content，以便存入历史
            response_content = response_text
            if result_json:
                response_content = f"报价完成！单号 {result_json.get('报价单号')}"
                is_done = True  # 任务结束
                # 自动流转给下单
                print("\n🔄 [Main] 自动触发下单流程...")
                active_agent_id = "sales_agent"
                # 这里可以构造一个假的用户输入触发 Agent 2
                user_input = f"请处理报价单 {result_json.get('报价单号')}，客户是 {result_json.get('客户')}"
                target_agent = "sales_agent"  # 强制跳转下一轮循环或直接执行
                # 为了简单，我们让它在下一次 while 循环处理，或者这里直接递归
                # 这里简单处理：解锁，等待用户确认或继续
            else:
                response_content = "请继续补充信息..."  # Agent 内部已经打印了回复

        if target_agent == "sales_agent":
            active_agent_id = "sales_agent"
            # 调用 Agent 2 (新版接口)
            last_msg, finished = agent_sales.run_sales_chat(user_input, session_id)
            response_content = last_msg

            if finished:
                print("✅ [Main] 下单任务闭环，释放锁定。")
                active_agent_id = None  # 解锁
            else:
                # 没结束（比如在问“客户名字是啥”），保持锁定
                pass

        elif target_agent == "unknown":
            print("🤖 System: 没听懂，请重试。")
            response_content = "System: Unknown intent."

        # 记录 AI 回复到历史 (这对 Supervisor 下次判断很重要)
        if response_content:
            global_history.append(AIMessage(content=response_content))


if __name__ == "__main__":
    # 预置数据方便测试
    db = database.get_db()
    db["quotations"]["Q1000"] = {"status": "Approved", "customer": "未知", "product": "P001", "total_amount": 500}
    main()