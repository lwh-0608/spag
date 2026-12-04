"""小红书自动化：发布流水线 + 客服机器人。

模块划分
--------
config    配置加载
browser   持久化浏览器 / 指纹 / 登录态
signer    页面内签名代签发（x-s / x-t / x-s-common）
api       接口层（browser / protocol 两种 transport）
publisher 图文笔记发布流水线
cs_bot    客服消息轮询 + 自动回复 + 转人工
intent    意图识别（规则 + 知识库 + LLM 兜底）
store     sqlite：去重、会话状态、发布记录
humanize  拟人节奏
"""

__version__ = "0.1.0"
