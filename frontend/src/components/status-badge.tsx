import {
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  Radio,
  TrendingDown,
  TrendingUp,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ProviderType } from "@/lib/types";
import { humanizeLabel } from "@/lib/utils";

export function ProviderBadge({ provider }: { provider: ProviderType }) {
  if (provider === "live_elevenlabs") {
    return (
      <Badge variant="live">
        <Radio className="h-3 w-3" />
        live_elevenlabs
      </Badge>
    );
  }
  return (
    <Badge variant="secondary">
      <FlaskConical className="h-3 w-3" />
      mock
    </Badge>
  );
}

export function PassFailBadge({ passed, isFlaky }: { passed: boolean; isFlaky?: boolean }) {
  if (isFlaky) {
    return (
      <Badge variant="warn">
        <AlertTriangle className="h-3 w-3" />
        Flaky
      </Badge>
    );
  }
  if (passed) {
    return (
      <Badge variant="pass">
        <CheckCircle2 className="h-3 w-3" />
        Pass
      </Badge>
    );
  }
  return (
    <Badge variant="fail">
      <XCircle className="h-3 w-3" />
      Fail
    </Badge>
  );
}

export function ComparisonBadge({
  status,
}: {
  status: "regression" | "improved" | "unchanged_pass" | "unchanged_fail" | "added" | "removed";
}) {
  if (status === "regression") {
    return (
      <Badge variant="fail">
        <TrendingDown className="h-3 w-3" />
        Regression
      </Badge>
    );
  }
  if (status === "improved") {
    return (
      <Badge variant="pass">
        <TrendingUp className="h-3 w-3" />
        Improved
      </Badge>
    );
  }
  if (status === "unchanged_pass") return <Badge variant="secondary">Stable Pass</Badge>;
  if (status === "unchanged_fail") return <Badge variant="warn">Unchanged Fail</Badge>;
  return <Badge variant="info">{humanizeLabel(status)}</Badge>;
}

export function CategoryBadge({ category }: { category: string }) {
  const short: Record<string, string> = {
    grounded_answer: "Grounded",
    tool_call: "Tool Call",
    guardrail: "Guardrail",
    multilingual: "Multilingual",
    interruption: "Barge-In",
    latency: "Latency SLA",
    regression: "Regression",
    flakiness: "Flakiness",
  };
  return <Badge variant="outline">{short[category] || humanizeLabel(category)}</Badge>;
}
