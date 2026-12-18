# PayCheck Agent Skill

本仓库只发布买方工具、使用说明和虚构数据。先读 README.md，实际使用见 [Skill](skills/paycheck-agent-skill/SKILL.md)。Python 3.11 以上，无第三方依赖。

- 本地运行 `python3 -I -B -m unittest discover -s tests -v`。所有测试均应通过，不应访问网络。
- 仅在需要检查服务状态时运行 `python3 -I -B skills/paycheck-agent-skill/scripts/status.py`。不要在测试、演示或自动化检查中创建预下单或付款。
- 不得提交真实订单、支付凭证、账号信息或完整回包。收到异常先保留原单，切勿重复付款。
- 缺陷或建议只提供脱敏复现步骤。维护环境中已有 z-feedback 时可通过该工具反馈阻塞，外部用户可使用仓库 Issues。
