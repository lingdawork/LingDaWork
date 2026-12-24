import { useEffect, useState } from "react";
import {
  Alert,
  AutoComplete,
  Button,
  Input,
  InputNumber,
  Modal,
  Space,
  Spin,
  Typography,
} from "antd";
import { Plus, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import { usageApi } from "../../../../api/modules/usage";
import type { UsagePriceEntry } from "../../../../api/types/usage";
import { apiErrorMessage } from "../../../../utils/apiError";
import { message } from "../../../../utils/antdMessage";

interface Props {
  open: boolean;
  models: string[];
  onClose: () => void;
  onSaved: () => void;
}

interface PriceRow {
  model: string;
  input: number | null;
  output: number | null;
  cache_read: number | null;
  cache_write: number | null;
}

function toRows(models: Record<string, UsagePriceEntry>): PriceRow[] {
  return Object.entries(models).map(([model, price]) => ({
    model,
    input: price.input,
    output: price.output,
    cache_read: price.cache_read,
    cache_write: price.cache_write,
  }));
}

export default function ModelPricingModal({
  open,
  models,
  onClose,
  onSaved,
}: Props) {
  const { t } = useTranslation();
  const [currency, setCurrency] = useState("USD");
  const [rows, setRows] = useState<PriceRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setError("");
    usageApi
      .getPricing()
      .then((book) => {
        setCurrency(book.currency || "USD");
        setRows(toRows(book.models));
      })
      .catch((exc) =>
        setError(apiErrorMessage(exc, t("tokenUsage.pricing.loadFailed"))),
      )
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const update = (index: number, patch: Partial<PriceRow>) => {
    setRows((current) =>
      current.map((row, i) => (i === index ? { ...row, ...patch } : row)),
    );
  };

  const save = async () => {
    const payload: Record<string, UsagePriceEntry> = {};
    for (const row of rows) {
      const model = row.model.trim();
      if (!model) continue;
      if (row.input == null || row.output == null) {
        setError(t("tokenUsage.pricing.missingPrice", { model }));
        return;
      }
      payload[model] = {
        input: row.input,
        output: row.output,
        cache_read: row.cache_read,
        cache_write: row.cache_write,
      };
    }
    setSaving(true);
    setError("");
    try {
      await usageApi.savePricing({
        currency: currency.trim() || "USD",
        models: payload,
      });
      message.success(t("tokenUsage.pricing.saved"));
      onSaved();
      onClose();
    } catch (exc) {
      setError(apiErrorMessage(exc, t("tokenUsage.pricing.saveFailed")));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={onClose}
      width={960}
      title={t("tokenUsage.pricing.title")}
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
        {t("tokenUsage.pricing.desc")}
      </Typography.Paragraph>

      <Space size={12} wrap style={{ marginBottom: 12 }}>
        <Typography.Text>{t("tokenUsage.pricing.currency")}</Typography.Text>
        <Input
          value={currency}
          onChange={(event) => setCurrency(event.target.value.toUpperCase())}
          style={{ width: 90 }}
          maxLength={8}
        />
        <Button
          icon={<Plus size={14} />}
          onClick={() =>
            setRows((current) => [
              ...current,
              {
                model: "",
                input: null,
                output: null,
                cache_read: null,
                cache_write: null,
              },
            ])
          }
        >
          {t("tokenUsage.pricing.addModel")}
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
        <div style={{ padding: "32px 0", textAlign: "center" }}>
          <Spin />
        </div>
      ) : rows.length === 0 ? (
        <Alert type="info" showIcon message={t("tokenUsage.pricing.empty")} />
      ) : (
        <Space direction="vertical" size={8} style={{ width: "100%" }}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "2fr repeat(4, 1fr) 40px",
              gap: 8,
              fontSize: 12,
              color: "rgba(0,0,0,0.45)",
            }}
          >
            <span>{t("tokenUsage.pricing.model")}</span>
            <span>{t("tokenUsage.pricing.input")}</span>
            <span>{t("tokenUsage.pricing.output")}</span>
            <span>{t("tokenUsage.pricing.cacheRead")}</span>
            <span>{t("tokenUsage.pricing.cacheWrite")}</span>
            <span />
          </div>
          {rows.map((row, index) => (
            <div
              key={`${index}-${row.model}`}
              style={{
                display: "grid",
                gridTemplateColumns: "2fr repeat(4, 1fr) 40px",
                gap: 8,
                alignItems: "center",
              }}
            >
              <AutoComplete
                value={row.model}
                options={models.map((value) => ({ value }))}
                onChange={(value) => update(index, { model: value })}
                placeholder={t("tokenUsage.pricing.modelPlaceholder")}
                filterOption={(input, option) =>
                  String(option?.value || "")
                    .toLowerCase()
                    .includes(input.toLowerCase())
                }
              />
              {(["input", "output", "cache_read", "cache_write"] as const).map(
                (field) => (
                  <InputNumber
                    key={field}
                    min={0}
                    step={0.01}
                    value={row[field]}
                    onChange={(value) => update(index, { [field]: value })}
                    placeholder="0"
                    style={{ width: "100%" }}
                  />
                ),
              )}
              <Button
                type="text"
                danger
                icon={<Trash2 size={14} />}
                onClick={() =>
                  setRows((current) => current.filter((_, i) => i !== index))
                }
              />
            </div>
          ))}
        </Space>
      )}

      <Typography.Paragraph
        type="secondary"
        style={{ marginTop: 14, marginBottom: 0, fontSize: 12 }}
      >
        {t("tokenUsage.pricing.unitHint")}
      </Typography.Paragraph>
    </Modal>
  );
}
