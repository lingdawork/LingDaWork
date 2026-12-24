# 模型价格簿与费用估算

Token 统计页给出的是用量，不是成本。LingDaWork 0.1.x 增加了一个**管理员维护的模型价格簿**，在用量总览里按真实 token 分段估算费用。它只做“可见与估算”，不做预算拦截、配额扣减，也不替代供应商账单。

## 在哪里配置

管理员进入 **控制台 → Token 统计 → 模型价格**，按供应商账单填写每 100 万 token 的单价：

| 字段 | 含义 |
| --- | --- |
| 模型 | 与用量记录中的 `model` 对齐，例如 `openai:gpt-4o-mini`；大小写不敏感 |
| 输入 / 1M | 未命中缓存的输入 token 单价 |
| 输出 / 1M | 输出 token 单价（已包含 reasoning token，不重复计费） |
| 缓存读 / 1M | 缓存命中读取单价；留空回退输入单价 |
| 缓存写 / 1M | 缓存写入单价；留空回退输入单价 |

支持用结尾 `*` 做前缀匹配，例如 `anthropic:*` 覆盖该供应商下的所有模型；精确匹配优先于通配。

价格簿是管理员级设置（`usage_model_pricing`），保存在应用设置中，默认币种 `USD`。**不会**内置任何厂商价格，避免过期价格被当成事实。

## 费用怎么算

对每条用量记录：

```
cost = uncached_input × input
     + cache_read     × cache_read（缺省用 input）
     + cache_write    × cache_write（缺省用 input）
     + output         × output
```

单价按每 1,000,000 token 折算。`total_tokens` 只用于展示，不参与计费，避免把缓存命中重复计价。

- 没有任何价格时，`estimated_cost = null`，前端不显示费用。
- 部分模型没有价格时，已定价部分照常计算，并返回 `priced_percent` 与 `unpriced_models`；**未配置的模型不做猜测**，费用可能偏低。
- 金额保留 6 位小数，避免小额调用被四舍五入成 0。

## API

管理员：

```http
GET /api/usage/pricing
PUT /api/usage/pricing
```

`PUT` 请求体：

```json
{
  "currency": "USD",
  "models": {
    "openai:gpt-4o-mini": { "input": 2, "output": 10, "cache_read": 0.5 }
  }
}
```

约束：模型名非空、不超过 200 字符；最多 200 个价格；输入/输出单价必填且不能为负。非管理员访问返回 403。

用量总览 `GET /api/usage/overview`（管理员为 `/api/admin/usage/overview`）在 `totals` 中新增：

- `estimated_cost`：估算费用，无价格时为 `null`
- `cost_currency`：币种
- `priced_percent`：按 token 计的价格覆盖率
- `unpriced_models`：未配置价格的模型列表

`trend.series` 与 `top_models` 的每条记录也带 `estimated_cost`，便于看趋势和按模型归因。

## 边界与后续

已交付：价格簿、总览费用、趋势/模型费用、管理员接口、前端配置与展示。

未交付，不能对外宣称：预算告警、按用户/部门预算、超预算拦截、费用配额扣减、账单对账、费用导出。这些需要先有预算模型和审批流，属于后续版本。

## Excel 导出

配置价格簿后，Token 统计导出的 `明细` 工作表会多出一列 `估算费用（币种）`，TOTAL 行同时汇总；未定价模型的该列为空，不做猜测。其余按天/按专家/按模型页仍以 token 为主。

## 月度预算与站内告警

管理员可在 Token 统计页点「月度预算」，设置自然月估算费用上限与预警比例（默认 80%）。

- 预算按**全局当月**统计，不受页面时间窗口、专家或模型筛选影响。
- 达到预警比例显示黄色提示，达到 100% 显示红色“已超预算”；未配置价格簿或币种不一致时返回明确状态，不计算使用率。
- 预算为 0 表示关闭。
- 这只是**站内提示**：不拦截模型调用、不扣减配额、不发送邮件/IM，也不替代财务账单。

接口（仅管理员）：

```http
GET /api/usage/budget
PUT /api/usage/budget
```

`PUT` 请求体：

```json
{ "monthly_limit": 100, "currency": "USD", "warn_percent": 80 }
```

返回 `status` 取值：`ok`、`warning`、`exceeded`、`not_configured`、`no_price_book`、`currency_mismatch`，并带 `spent`、`remaining`、`used_percent`、`priced_percent` 与当月起止时间。

预算使用价格簿估算，未定价模型会导致金额偏低；页面会用价格覆盖率提示这一点。
