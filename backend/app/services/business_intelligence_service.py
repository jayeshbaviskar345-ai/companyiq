"""Deterministic, evidence-ranked business intelligence over existing analytics."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd

from app.schemas.analysis import AutomatedEDAResponse, KPI
from app.schemas.business_insights import (
    BusinessCleaningContext,
    BusinessFinding,
    BusinessInsightScope,
    BusinessInsightsResponse,
    BusinessQualityContext,
)
from app.schemas.charts import ChartRecommendation
from app.services.analysis_service import analysis_service
from app.services.chart_service import chart_recommendation_service
from app.services.cleaning_service import cleaning_service
from app.services.errors import DatasetServiceError
from app.services.profiling_service import profiling_service
from app.services.quality_service import quality_service

logger = logging.getLogger(__name__)

_BENEFICIAL_TERMS = {
    "revenue", "sales", "profit", "income", "margin", "conversion", "productivity",
    "efficiency", "retention", "satisfaction", "yield", "return",
}
_COST_TERMS = {"cost", "costs", "expense", "expenses", "spend", "spending"}
_CUSTOMER_TERMS = {"customer", "client", "account"}


class BusinessIntelligenceService:
    """Synthesize existing deterministic results; never infer causes or fabricate values."""

    def generate(
        self,
        dataset_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        date_column: str | None = None,
        max_findings: int = 20,
    ) -> BusinessInsightsResponse:
        if start_date and end_date and start_date > end_date:
            raise DatasetServiceError(422, "start_date must be on or before end_date.")
        try:
            eda = analysis_service.analyze(
                dataset_id,
                start_date=start_date,
                end_date=end_date,
                date_column=date_column,
                top_categories=10,
                max_trend_series=20,
                max_trend_points=100,
                max_correlations=50,
                max_correlation_columns=20,
                max_kpis=50,
            )
            charts_response = chart_recommendation_service.recommend(
                dataset_id,
                chart_types=["bar"],
                max_charts=30,
                max_categories=10,
                max_data_points=500,
                start_date=start_date,
                end_date=end_date,
                date_column=date_column,
            )
            record, frame = cleaning_service.load_frame(dataset_id)
            profile = profiling_service.profile_frame(record, frame)
            quality = quality_service.assess_frame(record, frame, profile)
            lineage = cleaning_service.history(dataset_id).cleaning_history
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Business intelligence generation failed for dataset %s", dataset_id)
            raise DatasetServiceError(422, "Business insights could not be calculated safely for this dataset.") from error

        analyzed_frame = self._date_filter(frame, eda, start_date, end_date)
        findings: list[BusinessFinding] = []
        self._trend_findings(findings, eda)
        self._kpi_findings(findings, eda.kpis)
        self._segment_findings(findings, charts_response.charts)
        self._relationship_findings(findings, eda)
        self._quality_findings(findings, quality.issues)
        self._concentration_findings(findings, analyzed_frame, eda)
        findings = self._deduplicate_and_rank(findings)

        limitations = self._limitations(eda, charts_response.charts, findings, lineage)
        if len(findings) > max_findings:
            limitations.append(f"Findings were capped at {max_findings}; lower-ranked findings were omitted.")
            findings = findings[:max_findings]

        latest_cleaning = lineage[-1] if lineage else None
        cleaning_context = BusinessCleaningContext(
            has_cleaning_history=bool(lineage),
            latest_version=latest_cleaning.version_number if latest_cleaning else None,
            latest_cleaned_dataset_id=latest_cleaning.cleaned_dataset_id if latest_cleaning else None,
            note=(
                "Cleaning history is available; this analysis describes the requested dataset version."
                if lineage
                else "No applied cleaning history was found for this dataset lineage."
            ),
        )
        high_priority = sum(issue.severity in {"Critical", "High"} for issue in quality.issues)
        return BusinessInsightsResponse(
            dataset_id=record.dataset_id,
            original_filename=record.original_filename,
            generated_at=datetime.now(UTC),
            scope=BusinessInsightScope(
                total_rows=eda.scope.total_rows,
                analyzed_rows=eda.scope.analyzed_rows,
                total_columns=eda.scope.total_columns,
                date_column=eda.scope.date_column,
                start_date=eda.scope.start_date,
                end_date=eda.scope.end_date,
            ),
            likely_dataset_category=eda.classification.likely_category,
            classification=eda.classification,
            finding_count=len(findings),
            findings=findings,
            quality_context=BusinessQualityContext(
                quality_score=quality.quality_score,
                quality_level=quality.quality_level,
                issue_count=len(quality.issues),
                high_priority_issue_count=high_priority,
                scope_note="Quality scores and issues cover the full stored dataset, independent of any date-filtered insight scope.",
            ),
            cleaning_context=cleaning_context,
            limitations=limitations,
        )

    @classmethod
    def _trend_findings(cls, findings: list[BusinessFinding], eda: AutomatedEDAResponse) -> None:
        for trend in eda.time_trends:
            if trend.metric_column == "record_count" or len(trend.points) < 3:
                continue
            change = trend.latest_change_percent
            if change is None or abs(change) < 10:
                continue
            metric = trend.metric_column
            polarity = cls._metric_polarity(metric)
            direction = "increased" if change > 0 else "decreased"
            abs_change = abs(change)
            previous = trend.points[-2].value
            latest = trend.points[-1].value
            unusual = abs_change >= 50
            favorable = False
            if polarity is None:
                category = "Anomaly" if unusual else "Trend"
                severity = "High" if unusual and abs_change >= 100 else ("Medium" if unusual else "Low")
                title = f"{metric} {direction} sharply" if unusual else f"{metric} {direction} in the latest period"
                importance = 58 if unusual else 45
                action = "Validate the period values and investigate relevant operational context before assigning a cause."
            else:
                favorable = (change > 0 and polarity == "positive") or (change < 0 and polarity == "negative")
                category = "Anomaly" if unusual else ("Opportunity" if favorable and change < 0 else ("Performance" if favorable else "Risk"))
                severity = "High" if not favorable and abs_change >= 50 else ("Medium" if not favorable else "Low")
                title = f"{metric} {direction} sharply" if unusual else f"{metric} {direction} in the latest period"
                importance = 82 if not favorable and abs_change >= 50 else (72 if not favorable else 68)
                action = (
                    "Review the period-by-period values, confirm the trend persists, and identify contributing factors using source records."
                    if not favorable
                    else "Validate the period comparison and assess whether the observed direction is sustainable before changing plans."
                )
            if unusual:
                category = "Anomaly"
            explanation = (
                f"Observed {metric} was {latest:g} in {trend.points[-1].period}, versus {previous:g} in "
                f"{trend.points[-2].period} ({change:+.2f}%); values are aggregated by {trend.frequency} "
                f"using {trend.aggregation}. This comparison is descriptive and does not establish a cause."
            )
            findings.append(cls._make_finding(
                code=f"period:{trend.time_column}:{metric}:{trend.frequency}",
                title=title,
                category=category,
                severity=severity,
                importance=importance,
                evidence_strength=0.86 if len(trend.points) >= 4 else 0.76,
                explanation=explanation,
                supporting_metric=f"Latest-period change in {metric}",
                metric_value=change,
                metric_unit="percent",
                source_columns=[trend.time_column, metric],
                suggested_action=action,
                evidence={
                    "previous_period": trend.points[-2].period,
                    "previous_value": previous,
                    "latest_period": trend.points[-1].period,
                    "latest_value": latest,
                    "period_frequency": trend.frequency,
                    "period_count": len(trend.points),
                },
            ))

    @classmethod
    def _kpi_findings(cls, findings: list[BusinessFinding], kpis: list[KPI]) -> None:
        for kpi in kpis:
            name_tokens = set(cls._tokens(kpi.name))
            if "margin" in name_tokens and isinstance(kpi.value, (float, int)):
                if kpi.value < 0:
                    findings.append(cls._make_finding(
                        code=f"negative-kpi:{kpi.name.casefold()}",
                        title=f"Observed {kpi.name.lower()} is negative",
                        category="Risk",
                        severity="High" if kpi.value <= -10 else "Medium",
                        importance=82,
                        evidence_strength=0.88,
                        explanation=(f"The calculated {kpi.name} is {kpi.value:g}% from the observed source columns. "
                                     "This is an aggregate arithmetic result, not a diagnosis of why it is negative."),
                        supporting_metric=kpi.name,
                        metric_value=kpi.value,
                        metric_unit=kpi.unit or "percent",
                        source_columns=kpi.source_columns,
                        suggested_action="Check the underlying period and row-level revenue and profit values, then validate the accounting definitions and reporting scope.",
                        evidence={"formula": kpi.formula, "kpi_kind": kpi.kind},
                    ))
                elif kpi.value > 0:
                    findings.append(cls._make_finding(
                        code=f"positive-kpi:{kpi.name.casefold()}",
                        title=f"Positive observed {kpi.name.lower()}",
                        category="Performance",
                        severity="Low",
                        importance=55,
                        evidence_strength=0.76,
                        explanation=(f"The calculated {kpi.name} is {kpi.value:g}%. It is positive in the analyzed data, "
                                     "but no external benchmark or target is available to determine whether it is strong."),
                        supporting_metric=kpi.name,
                        metric_value=kpi.value,
                        metric_unit=kpi.unit or "percent",
                        source_columns=kpi.source_columns,
                        suggested_action="Compare this calculated margin with an approved internal target and review its movement across periods.",
                        evidence={"formula": kpi.formula, "kpi_kind": kpi.kind},
                    ))

        # Only calculate a cost/revenue comparison when both totals are present as existing EDA KPIs.
        revenue_kpi = next((k for k in kpis if cls._has_tokens(k.name, {"revenue", "sales"}) and cls._has_tokens(k.name, {"total"})), None)
        cost_kpi = next((k for k in kpis if cls._has_tokens(k.name, _COST_TERMS) and cls._has_tokens(k.name, {"total"})), None)
        if revenue_kpi and cost_kpi and revenue_kpi.value > 0 and cost_kpi.value >= 0:
            ratio = float(cost_kpi.value) / float(revenue_kpi.value) * 100
            if math.isfinite(ratio) and ratio > 100:
                findings.append(cls._make_finding(
                    code="cost-exceeds-revenue",
                    title="Observed costs exceed observed revenue",
                    category="Risk",
                    severity="High" if ratio >= 120 else "Medium",
                    importance=84,
                    evidence_strength=0.84,
                    explanation=(f"The existing EDA totals show costs of {cost_kpi.value:g} and revenue of {revenue_kpi.value:g}; "
                                 f"costs equal {ratio:.2f}% of revenue in this scope. This arithmetic comparison does not identify a cause."),
                    supporting_metric="Total cost as a percentage of total revenue",
                    metric_value=round(ratio, 4),
                    metric_unit="percent",
                    source_columns=list(dict.fromkeys(cost_kpi.source_columns + revenue_kpi.source_columns)),
                    suggested_action="Validate that cost and revenue cover the same dates, currency, entity, and accounting basis; then inspect the component totals.",
                    evidence={"total_cost": cost_kpi.value, "total_revenue": revenue_kpi.value},
                ))

    @classmethod
    def _segment_findings(cls, findings: list[BusinessFinding], charts: list[ChartRecommendation]) -> None:
        seen_metrics: set[tuple[str, str]] = set()
        for chart in charts:
            if chart.chart_type != "bar" or not chart.group_by or len(chart.source_columns) < 2 or len(chart.data) < 3:
                continue
            metric = chart.y_axis[0].label
            dimension = chart.group_by
            polarity = cls._metric_polarity(metric)
            if polarity is None:
                continue
            key = (metric.casefold(), dimension.casefold())
            if key in seen_metrics:
                continue
            valid: list[tuple[str, float, int]] = []
            for point in chart.data:
                value = point.get("value")
                category = point.get("category")
                if isinstance(value, (int, float)) and math.isfinite(float(value)) and category is not None:
                    count = point.get("count", 0)
                    valid.append((str(category), float(value), int(count) if isinstance(count, (int, float)) else 0))
            if len(valid) < 3:
                continue
            seen_metrics.add(key)
            values = [item[1] for item in valid]
            top = max(valid, key=lambda item: item[1])
            bottom = min(valid, key=lambda item: item[1])
            if top[1] == bottom[1]:
                continue
            source_columns = chart.source_columns
            if polarity == "positive":
                findings.append(cls._make_finding(
                    code=f"segment-high:{metric.casefold()}:{dimension.casefold()}",
                    title=f"Highest observed {metric} is in {top[0]}",
                    category="Performance",
                    severity="Low",
                    importance=62,
                    evidence_strength=0.73 if sum(item[2] for item in valid) >= 10 else 0.62,
                    explanation=(f"The chart-ready {chart.y_axis[0].aggregation} aggregation shows {metric} of {top[1]:g} for "
                                 f"{dimension}='{top[0]}', the highest of {len(valid)} returned groups. This is a relative comparison, not evidence of why the group performs differently."),
                    supporting_metric=f"{metric} by {dimension}",
                    metric_value=top[1],
                    source_columns=source_columns,
                    suggested_action="Compare this segment with other groups and validate differences in volume, time coverage, and business context before generalizing its practices.",
                    evidence={"group_value": top[0], "groups_compared": len(valid), "records_in_group": top[2], "aggregation": chart.y_axis[0].aggregation},
                ))
                findings.append(cls._make_finding(
                    code=f"segment-low:{metric.casefold()}:{dimension.casefold()}",
                    title=f"Lowest observed {metric} is in {bottom[0]}",
                    category="Opportunity",
                    severity="Medium",
                    importance=67,
                    evidence_strength=0.73 if sum(item[2] for item in valid) >= 10 else 0.62,
                    explanation=(f"The chart-ready {chart.y_axis[0].aggregation} aggregation shows {metric} of {bottom[1]:g} for "
                                 f"{dimension}='{bottom[0]}', the lowest of {len(valid)} returned groups. A lower aggregate may reflect group size or coverage; it does not by itself show low productivity or a cause."),
                    supporting_metric=f"{metric} by {dimension}",
                    metric_value=bottom[1],
                    source_columns=source_columns,
                    suggested_action="Compare per-record or rate-based measures and confirm comparable group sizes before prioritizing an intervention.",
                    evidence={"group_value": bottom[0], "groups_compared": len(valid), "records_in_group": bottom[2], "aggregation": chart.y_axis[0].aggregation},
                ))
            elif polarity == "negative":
                share = (top[1] / sum(values) * 100) if sum(values) > 0 and top[1] >= 0 else None
                if share is not None and share >= 50:
                    findings.append(cls._make_finding(
                        code=f"segment-cost-share:{metric.casefold()}:{dimension.casefold()}",
                        title=f"{top[0]} contributes the largest observed {metric} amount",
                        category="Risk",
                        severity="Medium",
                        importance=61,
                        evidence_strength=0.68,
                        explanation=(f"The highest grouped {metric} value is {top[1]:g} for {dimension}='{top[0]}', "
                                     f"representing {share:.2f}% of the returned positive grouped total. This indicates concentration of observed cost, not that the cost is avoidable."),
                        supporting_metric=f"Largest group share of {metric}",
                        metric_value=round(share, 4),
                        metric_unit="percent",
                        source_columns=source_columns,
                        suggested_action="Validate the grouping and inspect the cost components and activity levels for this segment before assessing savings potential.",
                        evidence={"group_value": top[0], "group_metric_value": top[1], "groups_compared": len(valid)},
                    ))

    @classmethod
    def _relationship_findings(cls, findings: list[BusinessFinding], eda: AutomatedEDAResponse) -> None:
        for pair in eda.correlations:
            coefficient = pair.coefficient
            if abs(coefficient) < 0.8 or pair.pair_count < 5:
                continue
            direction = "positive" if coefficient > 0 else "negative"
            findings.append(cls._make_finding(
                code=f"correlation:{pair.left_column}:{pair.right_column}",
                title=f"Strong {direction} relationship between {pair.left_column} and {pair.right_column}",
                category="Trend",
                severity="Low",
                importance=58 if abs(coefficient) < 0.9 else 64,
                evidence_strength=0.7 if pair.pair_count < 20 else 0.8,
                explanation=(f"Pearson r={coefficient:.3f} across {pair.pair_count} paired observations indicates a strong {direction} "
                             "linear association in the analyzed data. Association does not establish causation and may be affected by confounding or shared time trends."),
                supporting_metric="Pearson correlation coefficient",
                metric_value=coefficient,
                metric_unit="r",
                source_columns=[pair.left_column, pair.right_column],
                suggested_action="Inspect a scatter plot, validate both measures and their units, and test the relationship with relevant controls before using it for decisions.",
                evidence={"pair_count": pair.pair_count, "correlation_method": "Pearson"},
            ))

    @classmethod
    def _quality_findings(cls, findings: list[BusinessFinding], issues: list[Any]) -> None:
        selected = [issue for issue in issues if issue.severity in {"Critical", "High"} and issue.affected_count > 0]
        selected.sort(key=lambda item: (0 if item.severity == "Critical" else 1, -item.affected_count, item.code))
        for issue in selected[:4]:
            findings.append(cls._make_finding(
                code=f"quality:{issue.code}:{','.join(issue.columns)}",
                title=f"Data quality risk: {issue.message}",
                category="Risk",
                severity=issue.severity,
                importance=88 if issue.severity == "Critical" else 75,
                evidence_strength=0.9,
                explanation=f"The quality engine detected this issue in the stored dataset: {issue.message} It may affect interpretation of downstream metrics; it does not establish a business loss or operational cause.",
                supporting_metric=issue.code,
                metric_value=issue.affected_count,
                metric_unit="affected records or values",
                source_columns=issue.columns,
                suggested_action=issue.recommendation,
                evidence={"affected_count": issue.affected_count, "affected_percentage": issue.affected_percentage},
            ))

    @classmethod
    def _concentration_findings(
        cls,
        findings: list[BusinessFinding],
        frame: pd.DataFrame,
        eda: AutomatedEDAResponse,
    ) -> None:
        revenue_columns = [
            name for name in eda.classification.measure_columns
            if cls._has_tokens(name, {"revenue", "sales"})
        ]
        customer_columns = [
            name for name in eda.classification.identifier_columns
            if cls._has_tokens(name, _CUSTOMER_TERMS)
        ]
        if not revenue_columns or not customer_columns:
            return
        customer = customer_columns[0]
        revenue = revenue_columns[0]
        if customer not in frame.columns or revenue not in frame.columns or len(frame) < 10:
            return
        amounts = pd.to_numeric(frame[revenue], errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
        finite = np.isfinite(amounts) & (amounts > 0) & frame[customer].notna().to_numpy()
        if int(finite.sum()) < 10:
            return
        temp = pd.DataFrame({"customer": frame.loc[finite, customer].astype(str).to_numpy(), "revenue": amounts[finite]})
        if temp["customer"].nunique() < 3:
            return
        grouped = temp.groupby("customer", sort=False)["revenue"].sum()
        total = float(grouped.sum())
        if not math.isfinite(total) or total <= 0:
            return
        largest_customer_revenue = float(grouped.max())
        share = largest_customer_revenue / total * 100
        if share < 50:
            return
        findings.append(cls._make_finding(
            code=f"customer-concentration:{customer}:{revenue}",
            title="Observed revenue is concentrated in one customer",
            category="Risk",
            severity="High" if share >= 75 else "Medium",
            importance=79 if share >= 75 else 70,
            evidence_strength=0.82 if int(finite.sum()) >= 25 else 0.71,
            explanation=(f"The customer with the largest positive observed revenue total accounts for "
                         f"{share:.2f}% of positive revenue across {temp['customer'].nunique()} customers and {int(finite.sum())} rows. "
                         "This is a concentration indicator, not evidence that the relationship is at risk."),
            supporting_metric="Largest customer share of positive revenue",
            metric_value=round(share, 4),
            metric_unit="percent",
            source_columns=[customer, revenue],
            suggested_action="Validate customer identifiers and period coverage, then assess exposure against your approved concentration limits and account context.",
            evidence={"largest_customer_revenue": round(largest_customer_revenue, 4), "customer_count": int(temp["customer"].nunique()), "valid_positive_revenue_rows": int(finite.sum()), "positive_revenue_total": round(total, 4)},
        ))

    @classmethod
    def _limitations(
        cls,
        eda: AutomatedEDAResponse,
        charts: list[ChartRecommendation],
        findings: list[BusinessFinding],
        lineage: list[Any],
    ) -> list[str]:
        limitations: list[str] = [
            "Findings are deterministic observations from the uploaded data; they do not identify causes, validate accounting definitions, or replace business-owner review.",
            "No external targets, peer benchmarks, budgets, or verified reference data were supplied; absolute performance cannot be benchmarked.",
        ]
        if not eda.classification.time_columns:
            limitations.append("No valid date/time column was detected; period comparisons and date-based trend findings are unavailable.")
        elif not any(len(trend.points) >= 3 for trend in eda.time_trends):
            limitations.append("A date/time column was detected, but at least three aggregated periods were not available for reliable directional trend findings.")
        if not eda.kpis:
            limitations.append("No KPI was calculated for this scope; the dataset may lack supported numeric measures or contain no usable observations.")
        if not charts:
            limitations.append("No category comparison chart with usable aggregated data was produced; segment-level performance comparisons are unavailable.")
        if not eda.correlations:
            limitations.append("No suitable numeric relationship was calculated; pairwise association findings are unavailable.")
        if eda.scope.analyzed_rows < 10:
            limitations.append("Fewer than 10 rows are in scope; results may be sensitive to individual observations.")
        if eda.classification.category_confidence < 0.6:
            limitations.append("The business category has low heuristic confidence; column roles and business meanings should be verified.")
        if lineage:
            limitations.append("Cleaning history indicates one or more saved versions; findings apply to the requested dataset ID and are not a before/after business-performance comparison.")
        if not findings:
            limitations.append("No finding met the engine's minimum evidence and interpretation rules for this dataset.")
        return limitations

    @classmethod
    def _make_finding(
        cls,
        *,
        code: str,
        title: str,
        category: str,
        severity: str,
        importance: float,
        evidence_strength: float,
        explanation: str,
        supporting_metric: str,
        metric_value: bool | int | float | str | None,
        source_columns: list[str],
        suggested_action: str,
        metric_unit: str | None = None,
        evidence: dict[str, bool | int | float | str | None] | None = None,
    ) -> BusinessFinding:
        finite_value: bool | int | float | str | None = metric_value
        if isinstance(finite_value, float) and not math.isfinite(finite_value):
            finite_value = None
        safe_evidence: dict[str, bool | int | float | str | None] = {}
        for key, value in (evidence or {}).items():
            if isinstance(value, float) and not math.isfinite(value):
                continue
            safe_evidence[key] = value
        identity = "|".join([code, category, *source_columns])
        finding_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
        return BusinessFinding(
            finding_id=finding_id,
            title=title,
            category=category,  # type: ignore[arg-type]
            severity=severity,  # type: ignore[arg-type]
            importance_score=round(max(0, min(100, importance)), 2),
            evidence_strength=round(max(0, min(1, evidence_strength)), 3),
            explanation=explanation,
            supporting_metric=supporting_metric,
            metric_value=finite_value,
            metric_unit=metric_unit,
            source_columns=list(dict.fromkeys(source_columns)),
            suggested_action=suggested_action,
            evidence=safe_evidence,
        )

    @staticmethod
    def _deduplicate_and_rank(findings: list[BusinessFinding]) -> list[BusinessFinding]:
        unique: dict[tuple[str, tuple[str, ...]], BusinessFinding] = {}
        for finding in findings:
            key = (finding.title.casefold(), tuple(sorted(finding.source_columns)))
            current = unique.get(key)
            if current is None or (finding.importance_score, finding.evidence_strength) > (current.importance_score, current.evidence_strength):
                unique[key] = finding
        return sorted(
            unique.values(),
            key=lambda item: (-item.importance_score, -item.evidence_strength, item.title.casefold(), item.finding_id),
        )

    @staticmethod
    def _metric_polarity(name: str) -> str | None:
        tokens = set(BusinessIntelligenceService._tokens(name))
        if tokens & _COST_TERMS:
            return "negative"
        if tokens & _BENEFICIAL_TERMS:
            return "positive"
        return None

    @staticmethod
    def _has_tokens(name: str, terms: set[str]) -> bool:
        return bool(set(BusinessIntelligenceService._tokens(name)) & terms)

    @staticmethod
    def _tokens(value: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", value.casefold())

    @staticmethod
    def _date_filter(
        frame: pd.DataFrame,
        eda: AutomatedEDAResponse,
        start_date: date | None,
        end_date: date | None,
    ) -> pd.DataFrame:
        column = eda.scope.date_column
        if not column or column not in frame.columns or not (start_date or end_date):
            return frame
        parsed = pd.to_datetime(frame[column], errors="coerce", format="mixed", utc=True)
        mask = parsed.notna()
        if start_date:
            mask &= parsed >= pd.Timestamp(start_date, tz="UTC")
        if end_date:
            mask &= parsed < pd.Timestamp(end_date + timedelta(days=1), tz="UTC")
        return frame.loc[mask].copy()


business_intelligence_service = BusinessIntelligenceService()
