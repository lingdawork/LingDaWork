import { useEffect, useState } from "react";
import {
  Alert,
  Button,
  Input,
  InputNumber,
  Modal,
  Space,
  Spin,
  Typography,
} from "antd";
import { useTranslation } from "react-i18next";

import { usageApi } from "../../../../api/modules/usage";
import type { UsageBudgetStatus } from "../../../../api/types/usage";
import { apiErrorMessage } from "../../../../utils/apiError";
import { message } from "../../../../utils/antdMessage";

interface Props {
  open: boolean;
  onClose: () => void;
  onSaved: (status: UsageBudgetStatus) => void;
}

export default function BudgetModal({ open, onClose, onSaved }: Props) {
  const { t } = useTranslation();
  const [limit, setLimit] = useState<number | null>(null);
  const [currency, setCurrency] = useState("USD");
  const [warnPercent, setWarnPercent] = useState<number | null>(80);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setError("");
    usageApi
      .getBudget()
      .then((status) => {
        setLimit(status.configured ? status.monthly_limit : null);
        setCurrency(status.currency || status.spend_currency || "USD");
        setWarnPercent(status.warn_percent || 80);
      })
      .catch((exc) =>
        setError(apiErrorMessage(exc, t("tokenUsage.budget.loadFailed"))),
      )
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const save = async () => {
    setSaving(true);
    setError("");
    try {
      const status = await usageApi.saveBudget({
        monthly_limit: limit ?? 0,
        currency: currency.trim() || "USD",
        warn_percent: warnPercent ?? 80,
      });
      message.success(t("tokenUsage.budget.saved"));
      onSaved(status);
      onClose();
    } catch (exc) {
      setError(apiErrorMessage(exc, t("tokenUsage.budget.saveFailed")));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={onClose}
      width={520}
      title={t("tokenUsage.budget.title")}
      destroyOnClose
      footer={
        <Space>
          <Button onClick={onClose}>{t("common.cancel")}</Button>
          <Button type="primary" loading={saving} onClick={() => void save()}>
            {t("common.save")}
          </Button>
        </Space>
      }
    >
      <Typography.Paragraph type="secondary">
        {t("tokenUsage.budget.desc")}
      </Typography.Paragraph>
      {error ? (
        <Alert
          type="error"
          showIcon
          message={error}
          style={{ marginBottom: 12 }}
        />
      ) : null}
      {loading ? (
        <div style={{ padding: "24px 0", textAlign: "center" }}>
          <Spin />
        </div>
      ) : (
        <Space direction="vertical" size={14} style={{ width: "100%" }}>
          <div>
            <Typography.Text>
              {t("tokenUsage.budget.monthlyLimit")}
            </Typography.Text>
            <InputNumber
              min={0}
              step={1}
              value={limit}
              onChange={(value) => setLimit(value)}
              placeholder={t("tokenUsage.budget.disabledHint")}
              style={{ width: "100%", marginTop: 6 }}
            />
          </div>
          <div>
            <Typography.Text>{t("tokenUsage.budget.currency")}</Typography.Text>
            <Input
              value={currency}
              onChange={(event) =>
                setCurrency(event.target.value.toUpperCase())
              }
              maxLength={8}
              style={{ width: 120, marginTop: 6, display: "block" }}
            />
          </div>
          <div>
            <Typography.Text>
              {t("tokenUsage.budget.warnPercent")}
            </Typography.Text>
            <InputNumber
              min={1}
              max={100}
              value={warnPercent}
              onChange={(value) => setWarnPercent(value)}
              style={{ width: "100%", marginTop: 6 }}
            />
          </div>
        </Space>
      )}
      <Typography.Paragraph
        type="secondary"
        style={{ marginTop: 14, marginBottom: 0, fontSize: 12 }}
      >
        {t("tokenUsage.budget.boundary")}
      </Typography.Paragraph>
    </Modal>
  );
}
