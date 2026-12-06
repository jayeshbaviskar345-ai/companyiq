"""Deterministic chart recommendations and bounded chart-ready aggregations."""

from __future__ import annotations

import logging
import math
import re
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Literal

import numpy as np
import pandas as pd

from app.schemas.analysis import AutomatedEDAResponse
from app.schemas.charts import (
    Aggregation,
    ChartAxisConfiguration,
    ChartDataValue,
    ChartRecommendation,
    ChartRecommendationsResponse,
    ChartType,
)
from app.services.analysis_service import analysis_service
from app.services.cleaning_service import cleaning_service
from app.services.errors import DatasetServiceError

logger = logging.getLogger(__name__)
_SMALL_PIE_CATEGORY_LIMIT = 6
_MAX_DIMENSIONS = 8
_MAX_MEASURES = 6
_MAX_LINE_CHARTS = 5
_MAX_BAR_CHARTS = 6
_MAX_DISTRIBUTION_CHARTS = 3
_MAX_HISTOGRAMS = 4
_MAX_SCATTERS = 4
_MAX_HISTOGRAM_BINS = 12


class ChartRecommendationService:
    """Recommend useful chart families from a dataset's EDA results."""

    def recommend(
        self,
        dataset_id: str,
        *,
        chart_types: list[ChartType] | None = None,
        max_charts: int = 12,
        max_categories: int = 10,
        max_data_points: int = 500,
        sort_by: Literal["value", "category"] = "value",
        sort_order: Literal["asc", "desc"] = "desc",
        start_date: date | None = None,
        end_date: date | None = None,
        date_column: str | None = None,
    ) -> ChartRecommendationsResponse:
        """Build chart recommendations without mutating the stored dataset."""

        if start_date and end_date and start_date > end_date:
            raise DatasetServiceError(422, "start_date must be on or before end_date.")
        try:
            # Reuse EDA classifications, trend aggregates, correlation pairs and date validation.
            eda = analysis_service.analyze(
                dataset_id,
                start_date=start_date,
                end_date=end_date,
                date_column=date_column,
                top_categories=max_categories,
                max_trend_series=10,
                max_trend_points=max_data_points,
                max_correlations=min(50, max(10, max_charts * 4)),
                max_correlation_columns=20,
                max_kpis=1,
            )
            record, original_frame = cleaning_service.load_frame(dataset_id)
            frame = self._filter_frame(
                original_frame,
                eda,
                start_date=start_date,
                end_date=end_date,
            )
            selected = set(chart_types) if chart_types else None
            dimensions = [
                name for name in eda.classification.dimension_columns if name in frame.columns
            ]
            dimensions.sort(key=lambda name: (int(frame[name].nunique(dropna=True)), name.casefold()))
            measures = [
                name for name in eda.classification.measure_columns if name in frame.columns
            ][:_MAX_MEASURES]
            dimensions = dimensions[:_MAX_DIMENSIONS]

            notes = [
                "Chart recommendations use deterministic dtype, role, cardinality, and column-name heuristics; review chart semantics before business interpretation.",
                "Numeric aggregations exclude missing, invalid, and non-finite values; identifier columns are not used as measures.",
            ]
            if len(eda.classification.dimension_columns) > len(dimensions):
                notes.append(f"Dimension charting was limited to {_MAX_DIMENSIONS} columns with lower cardinality.")
            if len(eda.classification.measure_columns) > len(measures):
                notes.append(f"Measure charting was limited to the first {_MAX_MEASURES} classified measures.")
            if eda.classification.time_columns and not eda.time_trends:
                notes.append("No usable date-based trend was found for the selected rows; no line chart was generated.")
            if not eda.classification.time_columns:
                notes.append("No valid date/time column was detected; time-series charts were not generated.")

            families: list[list[ChartRecommendation]] = []
            line_charts = self._line_charts(dataset_id, eda, selected)
            families.append(line_charts)
            if selected is None or "line" in selected:
                if eda.classification.time_columns and eda.time_trends and not line_charts:
                    notes.append("Line charts require at least two valid aggregated date buckets.")
            families.append(
                self._bar_charts(
                    dataset_id,
                    frame,
                    dimensions,
                    measures,
                    selected,
                    max_categories=max_categories,
                    sort_by=sort_by,
                    sort_order=sort_order,
                )
            )
            families.append(
                self._distribution_charts(
                    dataset_id,
                    frame,
                    dimensions,
                    selected,
                    sort_by=sort_by,
                    sort_order=sort_order,
                )
            )
            families.append(
                self._histograms(dataset_id, frame, measures, selected)
            )
            scatter_charts, heatmap = self._relationship_charts(
                dataset_id,
                frame,
                eda,
                selected,
                max_data_points=max_data_points,
            )
            families.append(scatter_charts)
            families.append([heatmap] if heatmap is not None else [])

            charts = self._round_robin(families, max_charts)
            total_candidates = sum(len(family) for family in families)
            if total_candidates > len(charts):
                notes.append(f"Chart output was capped at {max_charts} recommendations.")
            if chart_types:
                notes.append("Only the requested chart types were considered.")
            if not charts:
                notes.append("The dataset did not contain enough valid structure or observations for the selected chart types.")

            return ChartRecommendationsResponse(
                dataset_id=record.dataset_id,
                original_filename=record.original_filename,
                generated_at=datetime.now(UTC),
                chart_count=len(charts),
                charts=charts,
                applied_chart_types=chart_types,
                max_charts=max_charts,
                max_categories=max_categories,
                max_data_points=max_data_points,
                date_column=eda.scope.date_column,
                start_date=start_date,
                end_date=end_date,
                notes=notes,
            )
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Chart recommendation failed for dataset %s", dataset_id)
            raise DatasetServiceError(422, "Charts could not be calculated safely for this dataset.") from error

    @classmethod
    def _line_charts(
        cls,
        dataset_id: str,
        eda: AutomatedEDAResponse,
        selected: set[ChartType] | None,
    ) -> list[ChartRecommendation]:
        if not cls._wants("line", selected):
            return []
        charts: list[ChartRecommendation] = []
        for trend in eda.time_trends[:_MAX_LINE_CHARTS]:
            if len(trend.points) < 2:
                continue
            is_record_count = trend.metric_column == "record_count"
            metric_label = "Record count" if is_record_count else trend.metric_column
            data = [
                {"period": point.period, trend.metric_column: point.value}
                for point in trend.points
                if math.isfinite(point.value)
            ]
            if not data:
                continue
            aggregation: Aggregation = "sum" if trend.aggregation == "sum" else (
                "average" if trend.aggregation == "mean" else "count"
            )
            charts.append(
                cls._chart(
                    dataset_id,
                    title=f"{metric_label} over time",
                    chart_type="line",
                    explanation=f"Shows {aggregation} {metric_label} by {trend.frequency} using the detected date column.",
                    x_axis=ChartAxisConfiguration(
                        data_key="period", label=trend.time_column, data_type="date"
                    ),
                    y_axis=[ChartAxisConfiguration(
                        data_key=trend.metric_column,
                        label=metric_label,
                        data_type="number",
                        aggregation=aggregation,
                    )],
                    source_columns=[trend.time_column] if is_record_count else [trend.time_column, trend.metric_column],
                    data=data,
                    group_by=trend.time_column,
                    sort_by="period",
                    sort_order="asc",
                )
            )
        return charts

    @classmethod
    def _bar_charts(
        cls,
        dataset_id: str,
        frame: pd.DataFrame,
        dimensions: list[str],
        measures: list[str],
        selected: set[ChartType] | None,
        *,
        max_categories: int,
        sort_by: Literal["value", "category"],
        sort_order: Literal["asc", "desc"],
    ) -> list[ChartRecommendation]:
        if not cls._wants("bar", selected):
            return []
        charts: list[ChartRecommendation] = []
        for dimension in dimensions:
            metric_columns: list[str | None] = measures[:2] if measures else [None]
            for measure in metric_columns:
                chart_data, aggregation = cls._grouped_data(
                    frame,
                    dimension,
                    measure,
                    max_categories=max_categories,
                    sort_by=sort_by,
                    sort_order=sort_order,
                )
                if len(chart_data) < 2:
                    continue
                value_key = "value"
                y_aggregation: Aggregation = aggregation or "count"
                y_label = measure if measure is not None else "Record count"
                explanation = (
                    f"Compares {y_label} across {dimension}; categories are grouped and sorted by {sort_by} ({sort_order})."
                    if measure is not None
                    else f"Compares record counts across {dimension}; categories are grouped and sorted by {sort_by} ({sort_order})."
                )
                charts.append(
                    cls._chart(
                        dataset_id,
                        title=f"{y_label} by {dimension}",
                        chart_type="bar",
                        explanation=explanation,
                        x_axis=ChartAxisConfiguration(
                            data_key="category", label=dimension, data_type="category"
                        ),
                        y_axis=[ChartAxisConfiguration(
                            data_key=value_key,
                            label=y_label,
                            data_type="number",
                            aggregation=y_aggregation,
                        )],
                        source_columns=[dimension] + ([measure] if measure else []),
                        data=chart_data,
                        group_by=dimension,
                        sort_by=sort_by,
                        sort_order=sort_order,
                    )
                )
                if len(charts) >= _MAX_BAR_CHARTS:
                    return charts
        return charts

    @classmethod
    def _distribution_charts(
        cls,
        dataset_id: str,
        frame: pd.DataFrame,
        dimensions: list[str],
        selected: set[ChartType] | None,
        *,
        sort_by: Literal["value", "category"],
        sort_order: Literal["asc", "desc"],
    ) -> list[ChartRecommendation]:
        chart_type: ChartType | None
        if selected is None:
            chart_type = "donut"
        elif "donut" in selected:
            chart_type = "donut"
        elif "pie" in selected:
            chart_type = "pie"
        else:
            return []
        charts: list[ChartRecommendation] = []
        for dimension in dimensions:
            series = frame[dimension].dropna()
            unique_count = int(series.nunique(dropna=True))
            if unique_count < 2 or unique_count > _SMALL_PIE_CATEGORY_LIMIT:
                continue
            counts = series.value_counts(dropna=True, sort=False)
            denominator = int(counts.sum())
            entries = [
                {
                    "category": cls._safe_data_value(category),
                    "value": int(count),
                    "count": int(count),
                    "percentage": cls._safe_number(float(count) * 100.0 / denominator),
                }
                for category, count in counts.items()
            ]
            entries = cls._sort_group_data(entries, sort_by, sort_order)
            charts.append(
                cls._chart(
                    dataset_id,
                    title=f"{dimension} share",
                    chart_type=chart_type,
                    explanation=f"Shows the percentage distribution of {dimension}; limited to {unique_count} observed categories.",
                    x_axis=ChartAxisConfiguration(
                        data_key="category", label=dimension, data_type="category"
                    ),
                    y_axis=[ChartAxisConfiguration(
                        data_key="percentage", label="Share of records", data_type="number", aggregation="percentage"
                    )],
                    source_columns=[dimension],
                    data=entries,
                    group_by=dimension,
                    sort_by=sort_by,
                    sort_order=sort_order,
                )
            )
            if len(charts) >= _MAX_DISTRIBUTION_CHARTS:
                break
        return charts

    @classmethod
    def _histograms(
        cls,
        dataset_id: str,
        frame: pd.DataFrame,
        measures: list[str],
        selected: set[ChartType] | None,
    ) -> list[ChartRecommendation]:
        if not cls._wants("histogram", selected):
            return []
        charts: list[ChartRecommendation] = []
        for measure in measures:
            values = pd.to_numeric(frame[measure], errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
            values = values[np.isfinite(values)]
            if values.size < 2:
                continue
            bin_count = min(_MAX_HISTOGRAM_BINS, max(2, int(math.ceil(math.sqrt(values.size)))))
            scale = max(float(np.max(np.abs(values))), 1.0)
            counts, scaled_edges = np.histogram(values / scale, bins=bin_count)
            edges = scaled_edges * scale
            data: list[dict[str, ChartDataValue]] = []
            for index, count in enumerate(counts):
                lower = cls._safe_number(float(edges[index]))
                upper = cls._safe_number(float(edges[index + 1]))
                if lower is None or upper is None:
                    continue
                data.append({
                    "bin_start": lower,
                    "bin_end": upper,
                    "range": f"{lower:g} to {upper:g}",
                    "count": int(count),
                })
            if not data:
                continue
            charts.append(
                cls._chart(
                    dataset_id,
                    title=f"{measure} distribution",
                    chart_type="histogram",
                    explanation=f"Shows the frequency distribution of {measure} across {len(data)} finite-value bins.",
                    x_axis=ChartAxisConfiguration(
                        data_key="bin_start", label=measure, data_type="number"
                    ),
                    y_axis=[ChartAxisConfiguration(
                        data_key="count", label="Observations", data_type="number", aggregation="count"
                    )],
                    source_columns=[measure],
                    data=data,
                    sort_by="bin",
                    sort_order="asc",
                )
            )
            if len(charts) >= _MAX_HISTOGRAMS:
                break
        return charts

    @classmethod
    def _relationship_charts(
        cls,
        dataset_id: str,
        frame: pd.DataFrame,
        eda: AutomatedEDAResponse,
        selected: set[ChartType] | None,
        *,
        max_data_points: int,
    ) -> tuple[list[ChartRecommendation], ChartRecommendation | None]:
        correlations = eda.correlations
        scatter_charts: list[ChartRecommendation] = []
        if cls._wants("scatter", selected):
            for pair in correlations:
                left = pd.to_numeric(frame[pair.left_column], errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
                right = pd.to_numeric(frame[pair.right_column], errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
                mask = np.isfinite(left) & np.isfinite(right)
                indexes = np.flatnonzero(mask)
                if indexes.size < 3:
                    continue
                if indexes.size > max_data_points:
                    sample_indices = np.linspace(0, indexes.size - 1, num=max_data_points, dtype=int)
                    indexes = indexes[sample_indices]
                data = [
                    {"x": float(left[index]), "y": float(right[index])}
                    for index in indexes
                ]
                scatter_charts.append(
                    cls._chart(
                        dataset_id,
                        title=f"{pair.right_column} vs {pair.left_column}",
                        chart_type="scatter",
                        explanation=f"Shows paired observations for {pair.left_column} and {pair.right_column}; Pearson r={pair.coefficient:.3f} across {pair.pair_count} valid pairs.",
                        x_axis=ChartAxisConfiguration(
                            data_key="x", label=pair.left_column, data_type="number"
                        ),
                        y_axis=[ChartAxisConfiguration(
                            data_key="y", label=pair.right_column, data_type="number"
                        )],
                        source_columns=[pair.left_column, pair.right_column],
                        data=data,
                        sort_by="none",
                        sort_order="asc",
                    )
                )
                if len(scatter_charts) >= _MAX_SCATTERS:
                    break

        heatmap: ChartRecommendation | None = None
        if cls._wants("heatmap", selected) and correlations:
            names = sorted({name for pair in correlations for name in (pair.left_column, pair.right_column)})
            matrix: dict[tuple[str, str], float] = {(name, name): 1.0 for name in names}
            for pair in correlations:
                matrix[(pair.left_column, pair.right_column)] = pair.coefficient
                matrix[(pair.right_column, pair.left_column)] = pair.coefficient
            data = [
                {"row": row, "column": column, "value": coefficient}
                for (row, column), coefficient in sorted(matrix.items())
            ]
            heatmap = cls._chart(
                dataset_id,
                title="Numeric correlation heatmap",
                chart_type="heatmap",
                explanation="Shows pairwise Pearson correlation coefficients for numeric measures; association does not imply causation.",
                x_axis=ChartAxisConfiguration(
                    data_key="column", label="Numeric measure", data_type="category"
                ),
                y_axis=[ChartAxisConfiguration(
                    data_key="row", label="Numeric measure", data_type="category"
                ), ChartAxisConfiguration(
                    data_key="value", label="Pearson correlation", data_type="number"
                )],
                source_columns=names,
                data=data,
                sort_by="category",
                sort_order="asc",
            )
        return scatter_charts, heatmap

    @classmethod
    def _grouped_data(
        cls,
        frame: pd.DataFrame,
        dimension: str,
        measure: str | None,
        *,
        max_categories: int,
        sort_by: Literal["value", "category"],
        sort_order: Literal["asc", "desc"],
    ) -> tuple[list[dict[str, ChartDataValue]], Aggregation | None]:
        if measure is None:
            counts = frame[dimension].dropna().value_counts(dropna=True, sort=False)
            entries = [
                {"category": cls._safe_data_value(category), "value": int(count), "count": int(count), "percentage": cls._safe_number(float(count) * 100.0 / int(counts.sum()))}
                for category, count in counts.items()
            ]
            return cls._sort_group_data(entries, sort_by, sort_order)[:max_categories], "count"

        numeric = pd.to_numeric(frame[measure], errors="coerce")
        values = numeric.to_numpy(dtype="float64", na_value=np.nan)
        finite = pd.Series(np.isfinite(values), index=frame.index)
        valid = frame[dimension].notna() & finite
        if not valid.any():
            return [], None
        temp = pd.DataFrame({"category": frame.loc[valid, dimension], "value": numeric.loc[valid]})
        aggregation: Literal["sum", "average"] = "sum" if cls._is_additive(measure) else "average"
        grouped = temp.groupby("category", dropna=True, sort=False)["value"]
        aggregate = grouped.sum() if aggregation == "sum" else grouped.mean()
        counts = grouped.count()
        total_count = int(counts.sum())
        entries: list[dict[str, ChartDataValue]] = []
        for category, value in aggregate.items():
            safe_value = cls._safe_number(float(value))
            if safe_value is None:
                continue
            count = int(counts.loc[category])
            entries.append({
                "category": cls._safe_data_value(category),
                "value": safe_value,
                "count": count,
                "percentage": cls._safe_number(count * 100.0 / total_count) if total_count else 0.0,
            })
        return cls._sort_group_data(entries, sort_by, sort_order)[:max_categories], aggregation

    @staticmethod
    def _is_additive(column_name: str) -> bool:
        tokens = set(re.findall(r"[a-z0-9]+", column_name.casefold()))
        additive = {"revenue", "sales", "amount", "profit", "expense", "expenses", "cost", "costs", "quantity", "qty", "units", "spend", "budget", "conversion", "conversions", "click", "clicks", "impression", "impressions"}
        non_additive = {"price", "rate", "margin", "percent", "percentage", "unit", "per"}
        return bool(tokens.intersection(additive)) and not bool(tokens.intersection(non_additive))

    @classmethod
    def _sort_group_data(
        cls,
        entries: list[dict[str, ChartDataValue]],
        sort_by: Literal["value", "category"],
        sort_order: Literal["asc", "desc"],
    ) -> list[dict[str, ChartDataValue]]:
        reverse = sort_order == "desc"
        if sort_by == "category":
            return sorted(entries, key=lambda row: str(row.get("category", "")).casefold(), reverse=reverse)
        return sorted(
            entries,
            key=lambda row: (float(row.get("value") or 0), str(row.get("category", "")).casefold()),
            reverse=reverse,
        )

    @staticmethod
    def _filter_frame(
        frame: pd.DataFrame,
        eda: AutomatedEDAResponse,
        *,
        start_date: date | None,
        end_date: date | None,
    ) -> pd.DataFrame:
        column = eda.scope.date_column
        if not column or column not in frame.columns or not (start_date or end_date):
            return frame
        dates = pd.to_datetime(frame[column], errors="coerce", format="mixed", utc=True)
        mask = dates.notna()
        if start_date:
            mask &= dates >= pd.Timestamp(start_date, tz="UTC")
        if end_date:
            mask &= dates < pd.Timestamp(end_date + timedelta(days=1), tz="UTC")
        return frame.loc[mask].copy()

    @staticmethod
    def _round_robin(
        families: list[list[ChartRecommendation]], max_charts: int
    ) -> list[ChartRecommendation]:
        result: list[ChartRecommendation] = []
        indexes = [0] * len(families)
        while len(result) < max_charts:
            advanced = False
            for family_index, family in enumerate(families):
                item_index = indexes[family_index]
                if item_index < len(family):
                    result.append(family[item_index])
                    indexes[family_index] += 1
                    advanced = True
                    if len(result) >= max_charts:
                        break
            if not advanced:
                break
        return result

    @staticmethod
    def _wants(chart_type: ChartType, selected: set[ChartType] | None) -> bool:
        return selected is None or chart_type in selected

    @staticmethod
    def _chart(
        dataset_id: str,
        *,
        title: str,
        chart_type: ChartType,
        explanation: str,
        x_axis: ChartAxisConfiguration,
        y_axis: list[ChartAxisConfiguration],
        source_columns: list[str],
        data: list[dict[str, ChartDataValue]],
        group_by: str | None = None,
        sort_by: Literal["value", "category", "period", "bin", "none"] = "none",
        sort_order: Literal["asc", "desc"] = "asc",
    ) -> ChartRecommendation:
        identity = "|".join([dataset_id, chart_type, title, *source_columns])
        return ChartRecommendation(
            chart_id=uuid.uuid5(uuid.NAMESPACE_URL, f"companyiq-chart:{identity}").hex,
            title=title,
            chart_type=chart_type,
            explanation=explanation,
            x_axis=x_axis,
            y_axis=y_axis,
            source_columns=source_columns,
            group_by=group_by,
            sort_by=sort_by,
            sort_order=sort_order,
            data=data,
        )

    @staticmethod
    def _safe_data_value(value: object) -> ChartDataValue:
        if pd.isna(value):
            return None
        if isinstance(value, (pd.Timestamp, datetime, date)):
            return value.isoformat()
        if isinstance(value, np.generic):
            value = value.item()
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return ChartRecommendationService._safe_number(value)
        return str(value)

    @staticmethod
    def _safe_number(value: float) -> float | None:
        return float(value) if math.isfinite(float(value)) else None


chart_recommendation_service = ChartRecommendationService()
