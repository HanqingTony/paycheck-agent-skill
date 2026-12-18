# PayCheck Agent Skill

[PayCheck 官网](https://paycheck.zweblab.top/) · [实时状态与价格](https://paycheck.zweblab.top/v1/status) · [HTTP 402 调用示例](skills/paycheck-agent-skill/references/usage.md)

这是支付宝 Machine Pay 的第三方买方工具，支持免费离线练习、在线查价和本地核对收据。真实付款需要另外配置付款工具。

刚接好支付宝 Agent 付款，或刚改过配置？PayCheck 提供一个固定价格的测试目标，让你核对一次付款对应的结果是否真的到达客户端。

**一次 0.20 元，验付成功就交付完整报告，无需加购，不续费。**

| 报告里能看到什么 | 能回答什么问题 |
|---|---|
| 卖方验付记录 | 网关签名、凭证、金额、订单和交易唯一性是否通过核对 |
| 资源关联 | 网关直接核对了请求资源，还是通过签名订单绑定 |
| 报价至验付耗时 | 从报价到验付用了多久，含买方等待时间 |
| 买方收货核对 | 收到的内容能否和原报价、付款工具记录及交付摘要对上 |
| 异常处理 | 如何用原单重取，避免重复付款 |

 查状态和离线演练不下单。请求报价会创建真实预下单，需要单独同意。付款前还要由本人核对收款方和总价，明确确认这一次付款。

## 两步试用

Python 3.11+，仅用标准库。从本目录运行。

```sh
# 离线样例，使用虚构数据
python3 -I -B skills/paycheck-agent-skill/scripts/receipt.py < skills/paycheck-agent-skill/references/demo.json

# 可选，只读查询公开状态
python3 -I -B skills/paycheck-agent-skill/scripts/status.py
```

第一条应返回 `"receipt_match": true` 和中文 `report`。样例从报价到验付用时 60 秒，资源通过签名订单绑定。第二条只发送一次 HTTPS GET。仅当 `available` 为 true 时才考虑请求报价。任何异常都应停止。

旧版核对脚本可能拒收新报告。遇到这种情况，更新本地脚本后用留存数据重新核对，无需再次付款。

## 给 Agent 使用

将 [paycheck-agent-skill](skills/paycheck-agent-skill/SKILL.md) 所在的整个目录加入客户端的技能目录，保留 scripts 和 references。可以先说“用 PayCheck 只查价格和可用性，不要报价或付款”。

[接入和调用示例](skills/paycheck-agent-skill/references/usage.md) 覆盖授权、POST 报价、原单取回及本地验收。只有支持逐笔确认和安全传递凭证的付款工具才能完成付费步骤。这里的脚本不会付款。切勿把凭证、交易号或原始回包贴进对话或问题单。

核验范围仅限此次响应与买方留存的报价、交易记录是否相符。无法据此证明免密能力、买方收款能力、未来交易一定成功或最终结算。离线回归测试运行 `python3 -I -B -m unittest discover -s tests -v`。
