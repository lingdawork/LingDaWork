import { useEffect, useState } from "react";
import {
  Alert,
  Button,
  Empty,
  Modal,
  Popconfirm,
  Progress,
  Space,
  Spin,
  Statistic,
  Tag,
  Typography,
} from "antd";
import { Play, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import {
  knowledgeBasesApi,
  type KnowledgeEvalCase,
  type KnowledgeEvalCaseResult,
  type KnowledgeEvalRun,
} from "../../api/modules/knowledgeBases";
import { apiErrorMessage } from "../../utils/apiError";

interface Props {
  open: boolean;
  kbId: string;
  kbName: string;
  onClose: () => void;
}

function ResultRow({
  result,
  labels,
}: {
  result: KnowledgeEvalCaseResult;
  labels: {
    hit: string;
    miss: string;
    rank: string;
    expected: string;
    elapsed: string;
    top: string;
    failed: string;
  };
}) {
  return (
    <div
      style={{
        border: "1px solid rgba(0,0,0,0.08)",
        borderRadius: 10,
        padding: "12px 14px",
        background: "#fff",
      }}
    >
      <Space size={8} wrap style={{ marginBottom: 4 }}>
        <Tag color={result.hit ? "green" : "red"}>
          {result.hit ? labels.hit : labels.miss}
        </Tag>
        <Typography.Text strong>{result.query}</Typography.Text>
        {result.rank !== null ? (
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            {labels.rank} #{result.rank}
          </Typography.Text>
        ) : null}
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          {labels.expected} {result.expected_count}
        </Typography.Text>
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          {labels.elapsed} {result.elapsed_ms} ms
        </Typography.Text>
      </Space>
      {result.error ? (
        <Typography.Text type="danger" style={{ fontSize: 12 }}>
          {labels.failed}: {result.error}
        </Typography.Text>
      ) : result.matched_filename ? (
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          {result.matched_filename}
        </Typography.Text>
      ) : result.top_passages.length > 0 ? (
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          {labels.top}:{" "}
          {result.top_passages
            .map((passage) => `#${passage.rank} ${passage.filename}`)
            .join(" · ")}
        </Typography.Text>
      ) : null}
    </div>
  );
}

export default function RetrievalEvalModal({
  open,
  kbId,
  kbName,
  onClose,
}: Props) {
  const { t } = useTranslation();
  const [cases, setCases] = useState<KnowledgeEvalCase[]>([]);
  const [run, setRun] = useState<KnowledgeEvalRun | null>(null);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      setCases((await knowledgeBasesApi.listEvalCases(kbId)).cases);
    } catch (exc) {
      setError(apiErrorMessage(exc, t("knowledgeBases.evalLoadFailed")));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    setRun(null);
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, kbId]);

  const execute = async () => {
    setRunning(true);
    setError("");
    try {
      setRun(await knowledgeBasesApi.runEvalCases(kbId));
    } catch (exc) {
      setError(apiErrorMessage(exc, t("knowledgeBases.evalRunFailed")));
    } finally {
      setRunning(false);
    }
  };

  const remove = async (caseId: string) => {
    setDeleting(caseId);
    setError("");
    try {
      await knowledgeBasesApi.deleteEvalCase(kbId, caseId);
      setCases((current) => current.filter((item) => item.case_id !== caseId));
      setRun((current) =>
        current
          ? {
              ...current,
              cases: current.cases.filter((item) => item.case_id !== caseId),
            }
          : current,
      );
    } catch (exc) {
      setError(apiErrorMessage(exc, t("knowledgeBases.evalDeleteFailed")));
    } finally {
      setDeleting(null);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={onClose}
      footer={null}
      width={860}
      title={t("knowledgeBases.evalTitle", { name: kbName })}
      destroyOnClose
    >
      <Typography.Paragraph type="secondary" style={{ marginBottom: 12 }}>
        {t("knowledgeBases.evalDesc")}
      </Typography.Paragraph>

      <Space size={10} wrap style={{ marginBottom: 14 }}>
        <Button
          type="primary"
          icon={<Play size={14} />}
          loading={running}
          disabled={cases.length === 0}
          onClick={() => void execute()}
        >
          {running
            ? t("knowledgeBases.evalRunning")
            : t("knowledgeBases.evalRun")}
        </Button>
        <Typography.Text type="secondary">
          {t("knowledgeBases.evalCaseCount", { count: cases.length })}
        </Typography.Text>
      </Space>

      {error ? (
        <Alert
          type="error"
          showIcon
          message={error}
          style={{ marginBottom: 12 }}
        />
      ) : null}

      {run ? (
        <Space
          size={24}
          wrap
          style={{
            width: "100%",
            padding: "12px 16px",
            marginBottom: 14,
            background: "#fafafa",
            borderRadius: 10,
          }}
        >
          <Statistic
            title={t("knowledgeBases.evalHitRate")}
            value={Math.round(run.summary.hit_rate * 1000) / 10}
            suffix="%"
          />
          <Statistic
            title={t("knowledgeBases.evalMrr")}
            value={run.summary.mrr}
            precision={3}
          />
          <Statistic
            title={t("knowledgeBases.evalHits")}
            value={`${run.summary.hits}/${run.summary.total}`}
          />
          <Statistic
            title={t("knowledgeBases.evalAvgMs")}
            value={run.summary.avg_elapsed_ms}
            suffix="ms"
          />
          <div style={{ width: 160 }}>
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              {t("knowledgeBases.evalHitRate")}
            </Typography.Text>
            <Progress
              percent={Math.round(run.summary.hit_rate * 100)}
              size="small"
              status={run.summary.hit_rate >= 0.8 ? "success" : "normal"}
            />
          </div>
        </Space>
      ) : null}

      {loading ? (
        <div style={{ padding: "32px 0", textAlign: "center" }}>
          <Spin />
        </div>
      ) : cases.length === 0 ? (
        <Empty description={t("knowledgeBases.evalEmpty")} />
      ) : (
        <Space direction="vertical" size={10} style={{ width: "100%" }}>
          {run
            ? run.cases.map((result) => (
                <ResultRow
                  key={result.case_id}
                  result={result}
                  labels={{
                    hit: t("knowledgeBases.evalHit"),
                    miss: t("knowledgeBases.evalMiss"),
                    rank: t("knowledgeBases.evalRank"),
                    expected: t("knowledgeBases.evalExpectedCount"),
                    elapsed: t("knowledgeBases.evalElapsed"),
                    top: t("knowledgeBases.evalTop"),
                    failed: t("knowledgeBases.evalCaseFailed"),
                  }}
                />
              ))
            : cases.map((item) => (
                <div
                  key={item.case_id}
                  style={{
                    border: "1px solid rgba(0,0,0,0.08)",
                    borderRadius: 10,
                    padding: "10px 14px",
                    background: "#fff",
                  }}
                >
                  <Space
                    size={8}
                    wrap
                    style={{ width: "100%", justifyContent: "space-between" }}
                  >
                    <Space size={8} wrap>
                      <Typography.Text strong>{item.query}</Typography.Text>
                      <Tag>
                        {t("knowledgeBases.evalExpectedCount")}{" "}
                        {item.expected_chunk_ids.length}
                      </Tag>
                      <Typography.Text
                        type="secondary"
                        style={{ fontSize: 12 }}
                      >
                        top-{item.k}
                        {item.include_graph
                          ? ` · ${t("knowledgeBases.retrievalGraphOn")}`
                          : ""}
                      </Typography.Text>
                    </Space>
                    <Popconfirm
                      title={t("knowledgeBases.evalDeleteConfirm")}
                      okText={t("common.delete")}
                      cancelText={t("common.cancel")}
                      onConfirm={() => void remove(item.case_id)}
                    >
                      <Button
                        size="small"
                        danger
                        type="text"
                        loading={deleting === item.case_id}
                        icon={<Trash2 size={13} />}
                      />
                    </Popconfirm>
                  </Space>
                  {item.note ? (
                    <Typography.Paragraph
                      type="secondary"
                      style={{ margin: "4px 0 0", fontSize: 12 }}
                    >
                      {item.note}
                    </Typography.Paragraph>
                  ) : null}
                </div>
              ))}
        </Space>
      )}
    </Modal>
  );
}
