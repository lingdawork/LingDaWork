import { useEffect, useState } from "react";
import {
  Alert,
  Button,
  Checkbox,
  Empty,
  Input,
  InputNumber,
  message,
  Modal,
  Space,
  Spin,
  Switch,
  Tag,
  Typography,
} from "antd";
import { Search, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";

import {
  knowledgeBasesApi,
  type KnowledgeRetrievalPreview,
  type KnowledgeRetrievalPreviewPassage,
} from "../../api/modules/knowledgeBases";
import { apiErrorMessage } from "../../utils/apiError";

interface Props {
  open: boolean;
  kbId: string;
  kbName: string;
  onClose: () => void;
}

function scoreLabel(value: number | null): string {
  return value === null ? "—" : value.toFixed(4);
}

function PassageCard({
  passage,
  labels,
  selected,
  onToggle,
}: {
  passage: KnowledgeRetrievalPreviewPassage;
  labels: {
    vector: string;
    rerank: string;
    graph: string;
    expected: string;
  };
  selected?: boolean;
  onToggle?: () => void;
}) {
  return (
    <div
      style={{
        border: selected ? "1px solid #1677ff" : "1px solid rgba(0,0,0,0.08)",
        borderRadius: 10,
        padding: "12px 14px",
        background: selected ? "#f0f7ff" : "#fff",
      }}
    >
      <Space size={8} wrap style={{ marginBottom: 6 }}>
        <Tag color="blue">#{passage.rank}</Tag>
        <Typography.Text strong>{passage.filename}</Typography.Text>
        {passage.path ? (
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            {passage.path}
          </Typography.Text>
        ) : null}
        <Tag>{`#${passage.ordinal + 1}`}</Tag>
        {passage.source === "graph" ? (
          <Tag color="purple" icon={<Sparkles size={12} />}>
            {labels.graph}
          </Tag>
        ) : null}
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          {labels.vector} {scoreLabel(passage.vector_score)}
        </Typography.Text>
        {passage.rerank_score !== null ? (
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            {labels.rerank} {scoreLabel(passage.rerank_score)}
          </Typography.Text>
        ) : null}
        {onToggle ? (
          <Checkbox checked={selected} onChange={onToggle}>
            {labels.expected}
          </Checkbox>
        ) : null}
      </Space>
      <Typography.Paragraph
        style={{ marginBottom: 0, whiteSpace: "pre-wrap" }}
        ellipsis={{ rows: 5, expandable: true, symbol: "…" }}
      >
        {passage.text}
      </Typography.Paragraph>
    </div>
  );
}

export default function RetrievalPreviewModal({
  open,
  kbId,
  kbName,
  onClose,
}: Props) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const [k, setK] = useState(5);
  const [includeGraph, setIncludeGraph] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<KnowledgeRetrievalPreview | null>(null);
  const [selectedChunks, setSelectedChunks] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setK(5);
    setIncludeGraph(true);
    setError("");
    setResult(null);
    setSelectedChunks([]);
  }, [open, kbId]);

  const toggleChunk = (chunkId: string) => {
    setSelectedChunks((current) =>
      current.includes(chunkId)
        ? current.filter((item) => item !== chunkId)
        : [...current, chunkId],
    );
  };

  const saveCase = async () => {
    if (!result || selectedChunks.length === 0) return;
    setSaving(true);
    setError("");
    try {
      await knowledgeBasesApi.createEvalCase(kbId, {
        query: result.query,
        expected_chunk_ids: selectedChunks,
        k: result.k,
        include_graph: result.graph.enabled,
      });
      setSelectedChunks([]);
      message.success(t("knowledgeBases.evalSaved"));
    } catch (exc) {
      setError(apiErrorMessage(exc, t("knowledgeBases.evalSaveFailed")));
    } finally {
      setSaving(false);
    }
  };

  const run = async () => {
    const cleaned = query.trim();
    if (!cleaned) {
      setError(t("knowledgeBases.retrievalEmptyQuery"));
      return;
    }
    setLoading(true);
    setError("");
    try {
      const preview = await knowledgeBasesApi.previewRetrieval(kbId, {
        query: cleaned,
        k,
        include_graph: includeGraph,
      });
      setResult(preview);
      setSelectedChunks([]);
    } catch (exc) {
      setError(apiErrorMessage(exc, t("knowledgeBases.retrievalError")));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={onClose}
      footer={null}
      width={860}
      title={t("knowledgeBases.retrievalTestTitle", { name: kbName })}
      destroyOnClose
    >
      <Typography.Paragraph type="secondary" style={{ marginBottom: 12 }}>
        {t("knowledgeBases.retrievalTestDesc")}
      </Typography.Paragraph>

      <Space.Compact style={{ width: "100%" }}>
        <Input.TextArea
          autoFocus
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t("knowledgeBases.retrievalQueryPlaceholder")}
          autoSize={{ minRows: 2, maxRows: 4 }}
          onKeyDown={(event) => {
            if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
              event.preventDefault();
              void run();
            }
          }}
        />
      </Space.Compact>

      <Space size={16} wrap style={{ marginTop: 12, marginBottom: 12 }}>
        <Space size={6}>
          <Typography.Text>{t("knowledgeBases.retrievalK")}</Typography.Text>
          <InputNumber
            min={1}
            max={20}
            value={k}
            onChange={(value) => setK(value ?? 5)}
            style={{ width: 72 }}
          />
        </Space>
        <Space size={6}>
          <Switch
            size="small"
            checked={includeGraph}
            onChange={setIncludeGraph}
          />
          <Typography.Text>
            {t("knowledgeBases.retrievalIncludeGraph")}
          </Typography.Text>
        </Space>
        <Button
          type="primary"
          icon={<Search size={14} />}
          loading={loading}
          onClick={() => void run()}
        >
          {loading
            ? t("knowledgeBases.retrievalRunning")
            : t("knowledgeBases.retrievalRun")}
        </Button>
      </Space>

      {error ? (
        <Alert
          type="error"
          showIcon
          message={error}
          style={{ marginBottom: 12 }}
        />
      ) : null}

      {loading ? (
        <div style={{ padding: "40px 0", textAlign: "center" }}>
          <Spin />
        </div>
      ) : result ? (
        <>
          <Space size={12} wrap style={{ marginBottom: 12 }}>
            <Typography.Text>
              {t("knowledgeBases.retrievalSummary", {
                count: result.passages.length,
                ms: result.elapsed_ms,
              })}
            </Typography.Text>
            <Typography.Text type="secondary">
              {t("knowledgeBases.retrievalDocsSearched", {
                count: result.documents_searched,
              })}
            </Typography.Text>
            <Typography.Text type="secondary">
              {t("knowledgeBases.retrievalCandidates", {
                count: result.candidate_count,
              })}
            </Typography.Text>
            <Tag color={result.rerank.usable ? "green" : "default"}>
              {result.rerank.usable
                ? t("knowledgeBases.retrievalRerankOn", {
                    model: result.rerank.model,
                  })
                : t("knowledgeBases.retrievalRerankOff")}
            </Tag>
            <Tag color={result.graph.enabled ? "purple" : "default"}>
              {result.graph.enabled
                ? t("knowledgeBases.retrievalGraphOn")
                : t("knowledgeBases.retrievalGraphOff")}
            </Tag>
          </Space>

          {result.passages.length === 0 ? (
            <Empty description={t("knowledgeBases.retrievalNoResults")} />
          ) : (
            <>
              <Space
                size={10}
                wrap
                style={{
                  width: "100%",
                  justifyContent: "space-between",
                  marginBottom: 8,
                }}
              >
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                  {t("knowledgeBases.evalPickHint")}
                </Typography.Text>
                <Button
                  size="small"
                  loading={saving}
                  disabled={selectedChunks.length === 0}
                  onClick={() => void saveCase()}
                >
                  {t("knowledgeBases.evalSaveCase", {
                    count: selectedChunks.length,
                  })}
                </Button>
              </Space>
              <Space direction="vertical" size={10} style={{ width: "100%" }}>
                {result.passages.map((passage) => (
                  <PassageCard
                    key={passage.chunk_id}
                    passage={passage}
                    selected={selectedChunks.includes(passage.chunk_id)}
                    onToggle={() => toggleChunk(passage.chunk_id)}
                    labels={{
                      vector: t("knowledgeBases.retrievalVectorScore"),
                      rerank: t("knowledgeBases.retrievalRerankScore"),
                      graph: t("knowledgeBases.retrievalGraphSource"),
                      expected: t("knowledgeBases.evalExpected"),
                    }}
                  />
                ))}
              </Space>
            </>
          )}

          {result.graph.facts.length > 0 ? (
            <div style={{ marginTop: 14 }}>
              <Typography.Text strong>
                {t("knowledgeBases.retrievalGraphFacts")}
              </Typography.Text>
              <ul style={{ margin: "6px 0 0", paddingLeft: 20 }}>
                {result.graph.facts.map((fact) => (
                  <li key={fact}>
                    <Typography.Text>{fact}</Typography.Text>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      ) : (
        <Empty description={t("knowledgeBases.retrievalHint")} />
      )}
    </Modal>
  );
}
