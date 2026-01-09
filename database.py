

# 模拟的全局数据库
# 在 Python 运行期间，只要进程不结束，这个字典就是所有模块共享的
MOCK_DB = {
    "customers": {
        "C888": {"name": "强尼银手", "status": "active"}
    },
    "products": {
        "P001": {"name": "电脑", "unit_price": 52000.00}
    },
    "quotations": {},  # 存储报价单
    "sales_orders": {},  # 存储销售订单

    # ID 计数器
    "q_counter": 1000,
    "so_counter": 5000
}


def get_db():
    return MOCK_DB