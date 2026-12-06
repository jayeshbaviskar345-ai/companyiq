"""Bounded, deterministic exploratory analysis and KPI discovery."""

from __future__ import annotations

import logging
import math
import re
from datetime import UTC, date, datetime, timedelta
from itertools import combinations
from typing import Any, Literal

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_datetime64_any_dtype, is_numeric_dtype

from app.schemas.analysis import (
    AnalysisScope,
    AutomatedEDAResponse,
    CategoricalDistribution,
    CategoryValue,
    ColumnClassification,
    CorrelationPair,
    DatasetClassification,
    KPI,
    NumericDistribution,
    PatternFinding,
    TimeTrend,
    TrendPoint,
    UnavailableKPI,
)
from app.schemas.quality import QualitySnapshot
from app.services.cleaning_service import cleaning_service
from app.services.errors import DatasetServiceError
from app.services.profiling_service import profiling_service
from app.services.quality_service import quality_service

logger = logging.getLogger(__name__)
_ID_NAME = re.compile(r"(?:^|[^a-z0-9])(id|identifier|code|sku)(?:$|[^a-z0-9])|(?:id|identifier|sku)$", re.I)
_CATEGORY_TERMS: dict[str, tuple[str, ...]] = {
    "sales": ("sales", "revenue", "order", "orders", "invoice", "invoices", "product", "products", "customer", "customers", "quantity", "units", "transaction", "transactions"),
    "finance": ("finance", "profit", "profits", "expense", "expenses", "cost", "costs", "income", "balance", "account", "accounts", "budget", "payment", "payments", "cash"),
    "hr": ("employee", "employees", "staff", "salary", "salaries", "payroll", "department", "departments", "tenure", "headcount", "hire", "hiring", "performance"),
    "operations": ("inventory", "stock", "shipment", "shipments", "delivery", "deliveries", "warehouse", "production", "supply", "fulfillment", "machine", "downtime"),
    "marketing": ("campaign", "campaigns", "click", "clicks", "impression", "impressions", "conversion", "conversions", "lead", "leads", "marketing", "advert", "channel", "channels", "engagement"),
}
_ADDITIVE_TERMS = {"revenue", "sales", "amount", "profit", "expense", "expenses", "cost", "costs", "quantity", "qty", "units", "spend", "budget", "conversions", "clicks", "impressions"}


class AutomatedEDAService:
    """Calculate reproducible EDA, trends, correlations, and available KPIs."""

    def analyze(
        self,
        dataset_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        date_column: str | None = None,
        top_categories: int = 10,
        max_trend_series: int = 10,
        max_trend_points: int = 100,
        max_correlations: int = 50,
        max_correlation_columns: int = 20,
        max_kpis: int = 30,
    ) -> AutomatedEDAResponse:
        """Analyze one bounded dataset; date filters apply to all calculated distributions and KPIs."""

        if start_date and end_date and start_date > end_date:
            raise DatasetServiceError(422, "start_date must be on or before end_date.")
        try:
            record, original_frame = cleaning_service.load_frame(dataset_id)
            original_profile = profiling_service.profile_frame(record, original_frame)
            quality_report = quality_service.assess_frame(record, original_frame, original_profile)
            classification = self._classify(original_frame, original_profile)

            date_columns = classification.time_columns
            selected_date_column = date_column or (date_columns[0] if date_columns else None)
            if date_column is not None and date_column not in date_columns:
                raise DatasetServiceError(422, "date_column must name a column detected as date/time.")
            if (start_date or end_date) and selected_date_column is None:
                raise DatasetServiceError(422, "A start_date or end_date filter requires a detected date/time column.")

            frame = original_frame
            if selected_date_column and (start_date or end_date):
                parsed = self._parse_dates(original_frame[selected_date_column])
                mask = parsed.notna()
                if start_date:
                    mask &= parsed >= pd.Timestamp(start_date, tz="UTC")
                if end_date:
                    exclusive_end = end_date + timedelta(days=1)
                    mask &= parsed < pd.Timestamp(exclusive_end, tz="UTC")
                frame = original_frame.loc[mask].copy()

            analysis_profile = (
                profiling_service.profile_frame(record, frame)
                if len(frame) != len(original_frame)
                else original_profile
            )
            numeric_distributions = self._numeric_distributions(frame, analysis_profile, classification)
            categorical_distributions = self._categorical_distributions(frame, analysis_profile, classification, top_categories)
            kpis, unavailable, kpi_notes = self._kpis(frame, classification, max_kpis)
            if len(frame) == 0 and (start_date or end_date):
                unavailable.append(UnavailableKPI(
                    name="KPIs for selected date range",
                    reason="No rows matched the requested inclusive date range, so values and ratios cannot be calculated for that period.",
                    required_columns=[selected_date_column] if selected_date_column else [],
                ))
            trends = self._time_trends(
                frame,
                classification,
                selected_date_column,
                max_trend_series,
                max_trend_points,
            )
            correlations, correlation_truncated = self._correlations(
                frame,
                classification,
                max_correlations,
                max_correlation_columns,
            )
            patterns = self._patterns(numeric_distributions, categorical_distributions, trends, correlations)

            notes = [
                "Column roles and business category are deterministic name, dtype, and cardinality heuristics; review them before business interpretation.",
                "Correlations describe pairwise association and do not establish causation.",
            ]
            if not kpis:
                notes.append("No KPI was calculated from the selected analysis rows; consult unavailable_kpis and the descriptive statistics for details.")
            notes.extend(kpi_notes)
            if trends:
                notes.append(f"Chart output is capped at {max_trend_series} time-series and the latest {max_trend_points} points per series.")
            if correlation_truncated:
                notes.append("Correlation output was limited by max_correlations or max_correlation_columns.")
            if len(frame) == 0 and len(original_frame) > 0:
                notes.append("The requested date range matched no rows; distributions, KPIs, and trends are empty.")

            return AutomatedEDAResponse(
                dataset_id=record.dataset_id,
                original_filename=record.original_filename,
                file_format=record.file_format,
                analyzed_at=datetime.now(UTC),
                scope=AnalysisScope(
                    total_rows=len(original_frame),
                    analyzed_rows=len(frame),
                    total_columns=len(frame.columns),
                    date_column=selected_date_column,
                    start_date=start_date,
                    end_date=end_date,
                ),
                classification=classification,
                numeric_distributions=numeric_distributions,
                categorical_distributions=categorical_distributions,
                kpis=kpis,
                unavailable_kpis=unavailable,
                time_trends=trends,
                correlations=correlations,
                patterns=patterns,
                data_quality_summary=self._quality_snapshot(quality_report),
                analysis_notes=notes,
            )
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Automated EDA failed for dataset %s", dataset_id)
            raise DatasetServiceError(422, "Dataset analysis could not be calculated safely.") from error

    @classmethod
    def _classify(cls, frame: pd.DataFrame, profile: Any) -> DatasetClassification:
        profile_by_name = {column.column_name: column for column in profile.columns}
        numeric_text_names = {
            warning.column_name
            for warning in profile.warnings
            if warning.code == "potentially_incorrect_data_type" and warning.column_name
        }
        classifications: list[ColumnClassification] = []
        for raw_name in frame.columns:
            name = str(raw_name)
            series = frame[raw_name]
            column_profile = profile_by_name.get(name)
            non_null = int(series.notna().sum())
            unique = int(series.nunique(dropna=True))
            tokens = cls._tokens(name)
            explicit_id = bool(_ID_NAME.search(name)) or any(token in {"id", "identifier", "sku", "code"} for token in tokens)
            if column_profile and column_profile.detected_data_type == "date":
                data_type: Literal["numeric", "categorical", "datetime", "boolean", "other"] = "datetime"
            elif is_bool_dtype(series.dtype):
                data_type = "boolean"
            elif is_numeric_dtype(series.dtype) and not is_datetime64_any_dtype(series.dtype):
                data_type = "numeric"
            elif name in numeric_text_names:
                data_type = "numeric"
            elif column_profile is not None and column_profile.detected_data_type == "categorical":
                data_type = "categorical"
            else:
                data_type = "other"

            unique_ratio = unique / non_null if non_null else 0.0
            cardinality_id = data_type == "categorical" and non_null >= 20 and unique_ratio >= 0.95
            is_id = explicit_id or cardinality_id
            if data_type == "datetime":
                role, confidence = "time", 0.95 if explicit_id is False else 0.75
                reason = "The profiler parsed this column as a date/time field."
            elif is_id:
                role = "identifier"
                confidence = 0.98 if explicit_id else 0.75
                reason = "The column name indicates an identifier." if explicit_id else "The categorical field has high cardinality and is nearly unique."
            elif data_type == "numeric":
                if name in numeric_text_names:
                    role, confidence, reason = "measure", 0.72, "The profiler found at least 90% numeric-like text values; calculations parse valid values and report rejected entries separately."
                else:
                    role, confidence, reason = "measure", 0.8, "Numeric values can be summarized as a measure; no identifier-name pattern was detected."
            elif data_type in {"categorical", "boolean"}:
                role, confidence, reason = "dimension", 0.8, "Categorical or boolean values can segment records."
            else:
                role, confidence, reason = "unclassified", 0.4, "The column did not match a supported analytic type heuristic."

            classifications.append(
                ColumnClassification(
                    column_name=name,
                    data_type=data_type,
                    role=role,
                    possible_measure=role == "measure",
                    possible_dimension=role == "dimension",
                    confidence=confidence,
                    reason=reason,
                    non_null_count=non_null,
                    unique_value_count=unique,
                )
            )

        category, confidence, evidence = cls._infer_category(classifications)
        return DatasetClassification(
            likely_category=category,
            category_confidence=confidence,
            category_evidence=evidence,
            measure_columns=[item.column_name for item in classifications if item.role == "measure"],
            dimension_columns=[item.column_name for item in classifications if item.role == "dimension"],
            identifier_columns=[item.column_name for item in classifications if item.role == "identifier"],
            time_columns=[item.column_name for item in classifications if item.role == "time"],
            columns=classifications,
        )

    @classmethod
    def _infer_category(
        cls, columns: list[ColumnClassification]
    ) -> tuple[Literal["sales", "finance", "hr", "operations", "marketing", "general"], float, list[str]]:
        names = [column.column_name for column in columns]
        counts: dict[str, list[str]] = {category: [] for category in _CATEGORY_TERMS}
        for name in names:
            tokens = set(cls._tokens(name))
            for category, terms in _CATEGORY_TERMS.items():
                if tokens.intersection(terms):
                    counts[category].append(name)
        ordered = sorted(counts, key=lambda item: (-len(counts[item]), list(_CATEGORY_TERMS).index(item)))
        best = ordered[0]
        score = len(counts[best])
        if score == 0:
            return "general", 0.0, []
        confidence = round(min(0.95, 0.4 + 0.15 * score), 2)
        evidence = [f"{name} has a {best}-related column name." for name in counts[best]]
        return best, confidence, evidence

    @staticmethod
    def _numeric_distributions(frame: pd.DataFrame, profile: Any, classification: DatasetClassification) -> list[NumericDistribution]:
        profiles = {column.column_name: column for column in profile.columns}
        result: list[NumericDistribution] = []
        for name in classification.measure_columns:
            if name not in frame.columns:
                continue
            raw_series = frame[name]
            series = pd.to_numeric(raw_series, errors="coerce")
            numeric_array = series.to_numpy(dtype="float64", na_value=np.nan)
            finite_mask = np.isfinite(numeric_array)
            values = series.loc[finite_mask].astype("float64")
            invalid_value_count = int((raw_series.notna() & series.isna()).sum())
            non_finite_count = int((series.notna() & ~pd.Series(finite_mask, index=series.index)).sum())
            numeric_stats = profiles.get(name).numeric_statistics if profiles.get(name) else None
            outlier_count = numeric_stats.outlier_count if numeric_stats else 0
            if numeric_stats is None and len(values) >= 4:
                q1 = values.quantile(0.25)
                q3 = values.quantile(0.75)
                spread = q3 - q1
                outlier_count = int(((values < q1 - 1.5 * spread) | (values > q3 + 1.5 * spread)).sum())
            result.append(
                NumericDistribution(
                    column_name=name,
                    count=int(values.count()),
                    missing_count=int(raw_series.isna().sum()),
                    invalid_value_count=invalid_value_count,
                    non_finite_count=non_finite_count,
                    mean=AutomatedEDAService._safe_float(values.mean()) if not values.empty else None,
                    median=AutomatedEDAService._safe_float(values.median()) if not values.empty else None,
                    minimum=AutomatedEDAService._safe_float(values.min()) if not values.empty else None,
                    maximum=AutomatedEDAService._safe_float(values.max()) if not values.empty else None,
                    standard_deviation=AutomatedEDAService._safe_float(values.std()) if len(values) > 1 else None,
                    first_quartile=AutomatedEDAService._safe_float(values.quantile(0.25)) if not values.empty else None,
                    third_quartile=AutomatedEDAService._safe_float(values.quantile(0.75)) if not values.empty else None,
                    skewness=AutomatedEDAService._safe_float(values.skew()) if len(values) >= 3 else None,
                    outlier_count=outlier_count,
                )
            )
        return result

    @staticmethod
    def _categorical_distributions(
        frame: pd.DataFrame,
        profile: Any,
        classification: DatasetClassification,
        top_categories: int,
    ) -> list[CategoricalDistribution]:
        outputs: list[CategoricalDistribution] = []
        for name in classification.dimension_columns:
            if name not in frame.columns:
                continue
            series = frame[name]
            counts = series.value_counts(dropna=True).head(top_categories)
            denominator = int(series.notna().sum())
            top_values = [
                CategoryValue(
                    value=AutomatedEDAService._json_scalar(value),
                    count=int(count),
                    percentage=round(int(count) * 100.0 / denominator, 2) if denominator else 0.0,
                )
                for value, count in counts.items()
            ]
            outputs.append(
                CategoricalDistribution(
                    column_name=name,
                    count=denominator,
                    unique_count=int(series.nunique(dropna=True)),
                    top_values=top_values,
                )
            )
        return outputs

    @classmethod
    def _kpis(
        cls,
        frame: pd.DataFrame,
        classification: DatasetClassification,
        max_kpis: int,
    ) -> tuple[list[KPI], list[UnavailableKPI], list[str]]:
        values = {name: cls._finite_values(frame[name]) for name in classification.measure_columns if name in frame.columns}
        candidates: list[KPI] = []
        unavailable: list[UnavailableKPI] = []
        notes: list[str] = []

        for name in classification.measure_columns:
            items = values.get(name, [])
            if not items:
                continue
            total_value = cls._safe_sum(items)
            mean = cls._safe_float(total_value / len(items)) if total_value is not None else None
            if mean is not None:
                candidates.append(
                    KPI(
                        name=f"Average {name}",
                        value=mean,
                        formula=f"sum(finite non-null {name}) / count(finite non-null {name})",
                        source_columns=[name],
                        explanation=f"Arithmetic mean of {len(items)} finite observed value(s) in '{name}'. This is a descriptive KPI, not an assumed business metric.",
                        kind="descriptive",
                    )
                )

        category = classification.likely_category
        revenue = cls._find_measure(classification.measure_columns, ("revenue", "sales"))
        if revenue is None and category == "sales":
            revenue = cls._find_measure(classification.measure_columns, ("amount",))
        profit = cls._find_measure(classification.measure_columns, ("profit", "income"))
        quantity = cls._find_measure(classification.measure_columns, ("quantity", "qty", "units"))
        expense = cls._find_measure(classification.measure_columns, ("expense", "expenses", "cost", "costs"))

        if revenue:
            total = cls._safe_sum(values.get(revenue, []))
            if total is not None:
                candidates.insert(0, KPI(
                    name=f"Total {revenue}", value=total, unit=None,
                    formula=f"sum(finite non-null {revenue})", source_columns=[revenue],
                    explanation=f"Sum of observed finite values in '{revenue}'; the column name suggests an additive sales/revenue measure.", kind="business",
                ))
        elif category == "sales":
            unavailable.append(UnavailableKPI(
                name="Total revenue or sales",
                reason="The dataset appears sales-related, but no numeric revenue, sales, or (when sales context is clear) amount measure was detected.",
                required_columns=["numeric revenue, sales, or amount column"],
            ))

        if profit:
            total_profit = cls._safe_sum(values.get(profit, []))
            if total_profit is not None:
                candidates.insert(0, KPI(
                    name=f"Total {profit}", value=total_profit, unit=None,
                    formula=f"sum(finite non-null {profit})", source_columns=[profit],
                    explanation=f"Sum of observed finite values in '{profit}', based on its profit-related column name.", kind="business",
                ))

        if expense:
            total_expense = cls._safe_sum(values.get(expense, []))
            if total_expense is not None:
                candidates.insert(0, KPI(
                    name=f"Total {expense}", value=total_expense, unit=None,
                    formula=f"sum(finite non-null {expense})", source_columns=[expense],
                    explanation=f"Sum of observed finite values in '{expense}', based on its expense/cost-related column name.", kind="business",
                ))

        if quantity:
            total_quantity = cls._safe_sum(values.get(quantity, []))
            if total_quantity is not None:
                candidates.insert(0, KPI(
                    name=f"Total {quantity}", value=total_quantity, unit=None,
                    formula=f"sum(finite non-null {quantity})", source_columns=[quantity],
                    explanation=f"Sum of observed finite values in '{quantity}'. Confirm the unit semantics before aggregating across records.", kind="business",
                ))

        if revenue and profit:
            denominator = cls._safe_sum(values.get(revenue, []))
            numerator = cls._safe_sum(values.get(profit, []))
            margin = cls._safe_float(numerator / denominator * 100) if denominator and numerator is not None else None
            if margin is not None:
                candidates.insert(0, KPI(
                    name="Profit margin", value=cls._round_value(margin), unit="percent",
                    formula=f"sum({profit}) / sum({revenue}) × 100", source_columns=[profit, revenue],
                    explanation="Profit as a percentage of the detected revenue/sales measure; computed from finite observed values.", kind="business",
                ))
            else:
                unavailable.append(UnavailableKPI(
                    name="Profit margin", reason=f"The detected '{revenue}' total is zero, so a ratio cannot be calculated.", required_columns=[profit, revenue]
                ))
        elif revenue and category in {"sales", "finance"}:
            unavailable.append(UnavailableKPI(
                name="Profit margin", reason="No numeric profit measure was detected alongside the revenue/sales measure.", required_columns=["numeric profit column", revenue]
            ))
        elif profit and category in {"sales", "finance"}:
            unavailable.append(UnavailableKPI(
                name="Profit margin", reason="A numeric profit/income measure exists, but no numeric revenue/sales measure was detected as the denominator.", required_columns=[profit, "numeric revenue or sales column"]
            ))

        order_id = cls._find_identifier(classification.identifier_columns, ("order", "invoice", "transaction"))
        customer_id = cls._find_identifier(classification.identifier_columns, ("customer", "client", "account"))
        employee_id = cls._find_identifier(classification.identifier_columns, ("employee", "staff"))
        if revenue and order_id:
            distinct_orders = int(frame[order_id].nunique(dropna=True))
            revenue_total = cls._safe_sum(values.get(revenue, []))
            if distinct_orders and revenue_total is not None:
                average_order_value = cls._safe_float(revenue_total / distinct_orders)
                if average_order_value is not None:
                    candidates.insert(0, KPI(
                        name="Average order value", value=cls._round_value(average_order_value), unit=None,
                        formula=f"sum({revenue}) / distinct_count({order_id})", source_columns=[revenue, order_id],
                        explanation="Observed revenue divided by distinct order identifiers. Assumes the revenue measure is additive at the row grain.", kind="business",
                    ))
        elif revenue and category == "sales":
            unavailable.append(UnavailableKPI(
                name="Average order value", reason="A numeric revenue/sales measure exists, but no order, invoice, or transaction identifier was detected.", required_columns=[revenue, "order_id or transaction_id"]
            ))

        if category == "hr" and employee_id:
            candidates.append(KPI(
                name="Distinct employees", value=int(frame[employee_id].nunique(dropna=True)), unit="employees",
                formula=f"distinct_count({employee_id})", source_columns=[employee_id],
                explanation="Count of unique non-null values in the column identified as an employee/staff key.", kind="business",
            ))
        elif customer_id:
            candidates.append(KPI(
                name="Distinct customers", value=int(frame[customer_id].nunique(dropna=True)), unit="customers",
                formula=f"distinct_count({customer_id})", source_columns=[customer_id],
                explanation="Count of unique non-null values in the column identified as a customer/client key.", kind="business",
            ))

        if category == "marketing":
            conversion = cls._find_measure(classification.measure_columns, ("conversion", "conversions"))
            denominator = cls._find_measure(classification.measure_columns, ("clicks", "visits", "sessions", "leads", "impressions"))
            if conversion and denominator:
                den = cls._safe_sum(values.get(denominator, []))
                num = cls._safe_sum(values.get(conversion, []))
                rate = cls._safe_float(num / den * 100) if den and num is not None else None
                if rate is not None:
                    candidates.insert(0, KPI(
                        name="Conversion rate", value=cls._round_value(rate), unit="percent",
                        formula=f"sum({conversion}) / sum({denominator}) × 100", source_columns=[conversion, denominator],
                        explanation="Detected conversions divided by the detected traffic/lead denominator; review whether both columns share the same population and period.", kind="business",
                    ))
                else:
                    unavailable.append(UnavailableKPI(name="Conversion rate", reason=f"The detected denominator '{denominator}' sums to zero.", required_columns=[conversion, denominator]))
            elif conversion:
                unavailable.append(UnavailableKPI(name="Conversion rate", reason="A conversion measure exists, but no numeric clicks, visits, sessions, leads, or impressions denominator was detected.", required_columns=[conversion, "numeric traffic or lead denominator"]))

        if category == "hr" and not employee_id:
            unavailable.append(UnavailableKPI(name="Headcount", reason="The dataset appears HR-related, but no employee or staff identifier was detected for a distinct-person count.", required_columns=["employee_id or staff_id"]))

        if not classification.measure_columns:
            unavailable.append(UnavailableKPI(name="Numeric summary KPIs", reason="No numeric measure columns were detected; averages, sums, and ratio KPIs cannot be calculated."))
        if len(candidates) > max_kpis:
            candidates = candidates[:max_kpis]
            notes.append(f"KPI output was capped at {max_kpis} items.")
        return candidates, unavailable, notes

    @classmethod
    def _time_trends(
        cls,
        frame: pd.DataFrame,
        classification: DatasetClassification,
        selected_date_column: str | None,
        max_trend_series: int,
        max_trend_points: int,
    ) -> list[TimeTrend]:
        if not selected_date_column or selected_date_column not in frame.columns:
            return []
        dates = cls._parse_dates(frame[selected_date_column])
        valid_dates = dates.notna()
        if not valid_dates.any():
            return []
        span_days = max(0, int((dates[valid_dates].max() - dates[valid_dates].min()).days))
        frequency: Literal["day", "week", "month", "quarter", "year"]
        if span_days <= 31:
            frequency = "day"
        elif span_days <= 180:
            frequency = "week"
        elif span_days <= 730:
            frequency = "month"
        elif span_days <= 3650:
            frequency = "quarter"
        else:
            frequency = "year"
        bucket = cls._period_buckets(dates, frequency)
        values = [name for name in classification.measure_columns if name in frame.columns]
        plans: list[tuple[str, Literal["sum", "mean", "count"]]] = []
        for name in values:
            plans.append((name, "sum" if cls._is_additive_measure(name) else "mean"))
        if not plans:
            plans.append(("record_count", "count"))
        trends: list[TimeTrend] = []
        for metric, aggregation in plans[:max_trend_series]:
            usable = valid_dates & bucket.notna()
            if aggregation == "count":
                grouped = bucket.loc[usable].value_counts().sort_index()
            else:
                numeric = pd.to_numeric(frame[metric], errors="coerce")
                finite = pd.Series(np.isfinite(numeric.to_numpy(dtype="float64", na_value=np.nan)), index=frame.index)
                usable &= finite
                values_numeric = numeric.loc[usable]
                grouping = bucket.loc[usable]
                grouped = values_numeric.groupby(grouping).agg(aggregation).sort_index()
            points = [
                TrendPoint(period=cls._period_text(period), value=float(cls._safe_float(value)))
                for period, value in grouped.items()
                if cls._safe_float(value) is not None
            ]
            points = points[-max_trend_points:]
            latest_change: float | None = None
            if len(points) >= 2 and points[-2].value != 0:
                latest_change = cls._round_value((points[-1].value - points[-2].value) / abs(points[-2].value) * 100)
            trends.append(TimeTrend(
                time_column=selected_date_column,
                metric_column=metric,
                aggregation=aggregation,
                frequency=frequency,
                points=points,
                latest_change_percent=latest_change,
            ))
        return trends

    @classmethod
    def _correlations(
        cls,
        frame: pd.DataFrame,
        classification: DatasetClassification,
        max_correlations: int,
        max_correlation_columns: int,
    ) -> tuple[list[CorrelationPair], bool]:
        candidates: list[tuple[str, pd.Series]] = []
        for name in classification.measure_columns:
            if name not in frame.columns:
                continue
            values = pd.to_numeric(frame[name], errors="coerce")
            values = values.where(np.isfinite(values.to_numpy(dtype="float64", na_value=np.nan)))
            if values.notna().sum() >= 3 and values.nunique(dropna=True) > 1:
                candidates.append((name, values))
        was_truncated = len(candidates) > max_correlation_columns
        candidates = candidates[:max_correlation_columns]
        pairs: list[CorrelationPair] = []
        for (left_name, left), (right_name, right) in combinations(candidates, 2):
            joined = pd.concat([left, right], axis=1).dropna()
            if len(joined) < 3 or joined.iloc[:, 0].nunique() <= 1 or joined.iloc[:, 1].nunique() <= 1:
                continue
            coefficient = cls._safe_float(joined.iloc[:, 0].corr(joined.iloc[:, 1]))
            if coefficient is None:
                continue
            pairs.append(CorrelationPair(
                left_column=left_name,
                right_column=right_name,
                coefficient=cls._round_value(coefficient),
                pair_count=len(joined),
            ))
        pairs.sort(key=lambda pair: (-abs(pair.coefficient), pair.left_column, pair.right_column))
        if len(pairs) > max_correlations:
            was_truncated = True
            pairs = pairs[:max_correlations]
        return pairs, was_truncated

    @classmethod
    def _patterns(
        cls,
        numeric: list[NumericDistribution],
        categorical: list[CategoricalDistribution],
        trends: list[TimeTrend],
        correlations: list[CorrelationPair],
    ) -> list[PatternFinding]:
        patterns: list[PatternFinding] = []
        for distribution in numeric:
            if distribution.outlier_count:
                patterns.append(PatternFinding(
                    code="potential_iqr_outliers",
                    title=f"Potential outliers in {distribution.column_name}",
                    explanation="IQR outliers are statistical flags, not proof of invalid or erroneous business values.",
                    source_columns=[distribution.column_name],
                    metrics={"outlier_count": distribution.outlier_count, "finite_count": distribution.count},
                ))
            if distribution.skewness is not None and abs(distribution.skewness) >= 2:
                patterns.append(PatternFinding(
                    code="highly_skewed_distribution",
                    title=f"Highly skewed values in {distribution.column_name}",
                    explanation=f"The sample skewness is {distribution.skewness:.2f}; consider robust summaries in addition to the mean.",
                    source_columns=[distribution.column_name],
                    metrics={"skewness": distribution.skewness},
                ))
        for distribution in categorical:
            if distribution.top_values and distribution.count >= 10 and distribution.top_values[0].percentage >= 80:
                top = distribution.top_values[0]
                patterns.append(PatternFinding(
                    code="dominant_category",
                    title=f"One category dominates {distribution.column_name}",
                    explanation="The most frequent observed category accounts for at least 80% of non-null values.",
                    source_columns=[distribution.column_name],
                    metrics={"category": top.value, "percentage": top.percentage, "count": top.count},
                ))
        for trend in trends:
            change = trend.latest_change_percent
            if change is not None and abs(change) >= 25:
                direction = "increased" if change > 0 else "decreased"
                patterns.append(PatternFinding(
                    code="large_period_change",
                    title=f"{trend.metric_column} {direction} sharply in the latest period",
                    explanation=f"The latest aggregated period {direction} by {abs(change):.2f}% versus the previous period. This is a descriptive change, not a causal explanation.",
                    source_columns=[trend.time_column, trend.metric_column],
                    metrics={"latest_change_percent": change, "frequency": trend.frequency},
                ))
        for correlation in correlations:
            if abs(correlation.coefficient) >= 0.75:
                direction = "positive" if correlation.coefficient > 0 else "negative"
                patterns.append(PatternFinding(
                    code="strong_pairwise_correlation",
                    title=f"Strong {direction} correlation: {correlation.left_column} and {correlation.right_column}",
                    explanation="Pearson correlation is strong in this dataset subset; association does not imply causation.",
                    source_columns=[correlation.left_column, correlation.right_column],
                    metrics={"pearson_r": correlation.coefficient, "pair_count": correlation.pair_count},
                ))
        patterns.sort(key=lambda item: (item.code, item.source_columns))
        return patterns

    @staticmethod
    def _find_measure(columns: list[str], terms: tuple[str, ...]) -> str | None:
        for name in columns:
            tokens = set(AutomatedEDAService._tokens(name))
            if not tokens.intersection({"price", "rate", "margin", "percent", "percentage", "unit", "per"}) and tokens.intersection(terms):
                return name
        return None

    @staticmethod
    def _is_additive_measure(name: str) -> bool:
        tokens = set(AutomatedEDAService._tokens(name))
        qualifiers = {"price", "rate", "margin", "percent", "percentage", "unit", "per"}
        return bool(tokens.intersection(_ADDITIVE_TERMS)) and not bool(tokens.intersection(qualifiers))

    @staticmethod
    def _find_identifier(columns: list[str], terms: tuple[str, ...]) -> str | None:
        for name in columns:
            tokens = set(AutomatedEDAService._tokens(name))
            if tokens.intersection(terms):
                return name
        return None

    @staticmethod
    def _tokens(value: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", value.casefold())

    @staticmethod
    def _finite_values(series: pd.Series) -> list[float]:
        values = pd.to_numeric(series, errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
        return [float(value) for value in values if math.isfinite(float(value))]

    @staticmethod
    def _safe_sum(values: list[float]) -> float | None:
        if not values:
            return None
        try:
            return AutomatedEDAService._safe_float(math.fsum(values))
        except (OverflowError, ValueError):
            return None

    @staticmethod
    def _parse_dates(series: pd.Series) -> pd.Series:
        try:
            return pd.to_datetime(series, errors="coerce", format="mixed", utc=True)
        except (TypeError, ValueError, OverflowError):
            return pd.to_datetime(pd.Series([pd.NaT] * len(series), index=series.index), utc=True)

    @staticmethod
    def _period_buckets(dates: pd.Series, frequency: str) -> pd.Series:
        naive = dates.dt.tz_convert(None)
        if frequency == "day":
            return naive.dt.floor("D")
        period_frequency = {"week": "W-SUN", "month": "M", "quarter": "Q", "year": "Y"}[frequency]
        return naive.dt.to_period(period_frequency).dt.start_time

    @staticmethod
    def _period_text(value: Any) -> str:
        if isinstance(value, pd.Timestamp):
            return value.date().isoformat()
        return str(value)

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None

    @classmethod
    def _round_value(cls, value: Any) -> float:
        number = cls._safe_float(value)
        if number is None:
            raise ValueError("A calculated metric was not finite.")
        return round(number, 6)

    @classmethod
    def _json_scalar(cls, value: Any) -> bool | int | float | str | None:
        if isinstance(value, np.generic):
            value = value.item()
        if value is None or value is pd.NA or value is pd.NaT:
            return None
        if isinstance(value, (pd.Timestamp, datetime, date)):
            return value.isoformat()
        if isinstance(value, float):
            return value if math.isfinite(value) else None
        if isinstance(value, (str, int, bool)):
            return value
        return str(value)

    @staticmethod
    def _quality_snapshot(report: Any):
        from app.schemas.quality import QualitySnapshot

        return QualitySnapshot(
            dataset_id=report.dataset_id,
            quality_score=report.quality_score,
            quality_level=report.quality_level,
            dimensions=report.dimensions,
        )


analysis_service = AutomatedEDAService()
