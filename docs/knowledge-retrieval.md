# 知识库检索调试台

用于回答一个运营问题：**为什么这条知识没有召回，或者召回错了？**

检索调试台不写入索引、不产生会话消息，只按聊天链路做一次只读预演：同一套 embedding 模型、向量索引、`retrieval_k`、图谱扩展和重排配置。因此它给出的结果就是聊天时 `search_knowledge` 会看到的结果，而不是另一套近似实现。

## 使用方式

1. 打开 **知识库** 页面，进入目标知识库。
2. 点击文档工具栏的 **检索测试**。
3. 输入真实用户会问的问题（不要只输入关键词），设置返回条数，选择是否启用图谱补充。
4. 执行后查看每条结果的向量分、重排分、来源和总耗时。

快捷键：`Ctrl+Enter`（Windows/Linux）或 `Cmd+Enter`（macOS）。

## API

```http
POST /api/knowledge-bases/{kb_id}/retrieval-preview
Authorization: Bearer <token>
Content-Type: application/json

{
  "query": "退款多久到账",
  "k": 5,
  "include_graph": true
}
```

约束：`query` 1–2000 字符；`k` 1–20；`include_graph` 默认 `true`。调用者必须对该知识库有读权限。

响应示例：

```json
{
  "query": "退款多久到账",
  "k": 5,
  "candidate_count": 25,
  "documents_searched": 12,
  "passages": [
    {
      "rank": 1,
      "chunk_id": "01J...",
      "doc_id": "01J...",
      "filename": "售后政策.md",
      "path": "客服/退款",
      "ordinal": 3,
      "text": "原路退回，通常 1-3 个工作日到账。",
      "vector_score": 0.8123,
      "rerank_score": 6.421,
      "source": "vector"
    }
  ],
  "graph": {"enabled": true, "facts": ["退款政策 -> 适用于 -> 未发货订单"]},
  "rerank": {"enabled": true, "usable": true, "model": "BAAI/bge-reranker-v2-m3"},
  "elapsed_ms": 486.2
}
```

字段说明：

- `vector_score`：向量相似度，越高越相近。
- `rerank_score`：启用重排时的模型打分，量纲与向量分不同，只用于同一批结果内排序。
- `source`：`vector` 表示向量召回；`graph` 表示由知识图谱关系补充进来的段落。
- `candidate_count` 与 `k` 的差距反映候选池大小；候选很少通常意味着切分过碎、文档未完成索引，或问题与文档措辞差异过大。
- `documents_searched` 为该知识库当前可检索文档数，为 0 时先检查文档状态。
- `rerank.usable=false` 表示配置了重排但模型不可用，本次按向量顺序返回。

## 排查路径

| 现象 | 优先检查 |
|---|---|
| 完全无结果 | 文档是否 `indexed`；embedding 模型是否与建库时一致；知识库是否启用 |
| 有结果但排序靠后 | 换更接近文档措辞的问法；查看 `rerank_score` 是否把正确段落压低；确认重排模型语言是否匹配 |
| 召回段落被切碎 | 调整 `chunk_size` / `chunk_overlap` 后重建索引 |
| 只有图谱结果相关 | 向量召回不足，检查 embedding 质量或补充同义表述 |
| 正确文档完全未进入候选 | 检查文档是否在子目录且未被索引；检查检索范围与 ACL |
| 耗时明显偏高 | 查看 `elapsed_ms`；重排与图谱扩展都会增加时延，可先关闭图谱对比 |

## 边界

- 仅做检索预演，不调用大模型生成答案，因此不能用于评估最终回答质量。
- 不保存历史查询；需要沉淀评测集时应另行导出问题与期望文档。
- 检索结果受当前索引快照影响，重建索引前后的结果不可直接比较。

## 评测集与 Bad Case 回流

调试台解决单次问题，评测集解决“改完到底有没有变好”。

1. 在检索测试结果里勾选**真正正确的段落**，点击“保存为评测用例（n）”。
2. 关闭弹窗，进入“检索评测”，查看已保存用例。
3. 点击“运行全部用例”，得到命中率、MRR、命中数、平均耗时和逐条结果。
4. 未命中的用例显示当前 Top 3，便于判断是召回缺失还是排序错误。

指标口径：

- **命中率 hit@k**：期望段落中任意一个出现在该用例的 top-k 内，即算命中。
- **MRR**：取第一个命中段落的排名 `r`，贡献 `1/r`，再对所有用例取平均。命中在第 1 位得 1.0，第 2 位得 0.5。
- 单条用例执行异常会记录为 `error`，不中断其余用例，并计入 `summary.errors`。

接口：

```http
GET    /api/knowledge-bases/{kb_id}/eval-cases
POST   /api/knowledge-bases/{kb_id}/eval-cases
DELETE /api/knowledge-bases/{kb_id}/eval-cases/{case_id}
POST   /api/knowledge-bases/{kb_id}/eval-runs
```

保存用例请求体：

```json
{
  "query": "退款多久到账",
  "expected_chunk_ids": ["01J..."],
  "note": "来自线上 Bad Case",
  "k": 5,
  "include_graph": false
}
```

限制与边界：

- 每个知识库最多 200 条用例，每条最多 20 个期望段落。
- 用例是知识库级共享资产；读权限可查看和运行，写权限才能新增或删除。
- 评测会实际调用 embedding 与重排，用例越多耗时越长；200 条属于上限，不是推荐日常规模。
- 评测结果只反映当前索引快照。重建索引、换 embedding 模型或改切分参数后应重新跑基线，不能直接和旧结果比较。
- 当前不保存历史运行记录，也不支持“期望答案为无结果”的负样本用例。
