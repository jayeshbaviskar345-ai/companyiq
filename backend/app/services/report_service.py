"""Executive PDF report orchestration and safe report lifecycle."""

from __future__ import annotations

import logging
import os
import re
import tempfile
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from typing import BinaryIO

from app.core.config import BACKEND_ROOT, settings
from app.schemas.reports import ReportCreateRequest, ReportListResponse, ReportMetadata
from app.services.ai_insights_service import ai_insights_service
from app.services.analysis_service import analysis_service
from app.services.business_intelligence_service import business_intelligence_service
from app.services.chart_service import chart_recommendation_service
from app.services.dataset_service import dataset_service
from app.services.errors import DatasetServiceError
from app.services.pdf_report import build_pdf_report
from app.services.quality_service import quality_service
from app.services.report_repository import ReportRepository

logger = logging.getLogger(__name__)
_REPORT_ID = re.compile(r"^[a-f0-9]{32}$")


class ReportService:
    """Generate and manage dataset-scoped executive PDF reports."""

    @property
    def storage_dir(self) -> Path:
        value = Path(settings.report_storage_dir).expanduser()
        return value.resolve() if value.is_absolute() else (BACKEND_ROOT / value).resolve()

    @property
    def repository(self) -> ReportRepository:
        return ReportRepository(dataset_service.repository.database_path)

    def create(self, dataset_id: str, request: ReportCreateRequest) -> ReportMetadata:
        dataset, _ = dataset_service.get_stored_source(dataset_id)
        if request.start_date and request.end_date and request.start_date > request.end_date:
            raise DatasetServiceError(422, "The report start date must be on or before the end date.")
        try:
            analysis = analysis_service.analyze(
                dataset_id,
                start_date=request.start_date,
                end_date=request.end_date,
                date_column=request.date_column,
                top_categories=10,
                max_trend_series=12,
                max_trend_points=36,
                max_correlations=30,
                max_correlation_columns=15,
                max_kpis=30,
            )
            quality = quality_service.assess(dataset_id)
            business = business_intelligence_service.generate(
                dataset_id,
                start_date=request.start_date,
                end_date=request.end_date,
                date_column=request.date_column,
                max_findings=20,
            )
            charts = chart_recommendation_service.recommend(
                dataset_id,
                chart_types=["bar", "line", "pie", "donut", "histogram", "scatter"],
                max_charts=8,
                max_categories=10,
                max_data_points=36,
                date_column=request.date_column,
                start_date=request.start_date,
                end_date=request.end_date,
            )
            ai = ai_insights_service.generate(dataset_id)
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Executive report context assembly failed for %s", dataset_id)
            raise DatasetServiceError(422, "The executive report could not be assembled from this dataset.") from error

        report_id = uuid.uuid4().hex
        generated_at = datetime.now(UTC)
        storage_filename = f"{report_id}.pdf"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        final_path = self._safe_storage_path(storage_filename)
        temporary_path: Path | None = None
        persisted = False
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=f".{report_id}.", suffix=".pdf", dir=self.storage_dir, delete=False
            ) as target:
                temporary_path = Path(target.name)
            build_pdf_report(
                temporary_path,
                dataset=dataset,
                analysis=analysis,
                quality=quality,
                business=business,
                charts=charts,
                ai=ai,
                analysis_date=generated_at.date(),
            )
            file_size = temporary_path.stat().st_size
            if file_size < 1:
                raise DatasetServiceError(500, "The generated report was empty.")
            os.replace(temporary_path, final_path)
            temporary_path = None
            metadata = ReportMetadata(
                report_id=report_id,
                dataset_id=dataset_id,
                original_filename=dataset.original_filename,
                generated_at=generated_at,
                analysis_date=generated_at.date(),
                file_size=file_size,
            )
            self.repository.add(metadata, storage_filename)
            persisted = True
            return metadata
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Executive PDF report generation failed for %s", dataset_id)
            raise DatasetServiceError(500, "The executive PDF report could not be generated.") from error
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            if final_path.exists() and not persisted:
                final_path.unlink(missing_ok=True)

    def list(self, dataset_id: str) -> ReportListResponse:
        dataset_service.get_stored_source(dataset_id)
        items = self.repository.list_for_dataset(dataset_id)
        return ReportListResponse(dataset_id=dataset_id, total=len(items), items=items)

    def get_file(self, dataset_id: str, report_id: str) -> tuple[ReportMetadata, Path]:
        self._validate_report_id(report_id)
        dataset_service.get_stored_source(dataset_id)
        found = self.repository.get(dataset_id, report_id)
        if found is None:
            raise DatasetServiceError(404, "Report not found.")
        metadata, storage_filename = found
        path = self._safe_storage_path(storage_filename)
        if not path.is_file():
            raise DatasetServiceError(404, "The generated report file is unavailable.")
        return metadata, path

    def delete(self, dataset_id: str, report_id: str) -> None:
        metadata, path = self.get_file(dataset_id, report_id)
        try:
            path.unlink(missing_ok=True)
            if self.repository.delete(dataset_id, metadata.report_id) is None:
                raise DatasetServiceError(404, "Report not found.")
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Report deletion failed for %s", report_id)
            raise DatasetServiceError(500, "The report could not be deleted.") from error

    def delete_for_dataset(self, dataset_id: str) -> None:
        filenames = self.repository.delete_for_dataset(dataset_id)
        for filename in filenames:
            try:
                self._safe_storage_path(filename).unlink(missing_ok=True)
            except DatasetServiceError:
                logger.warning("Skipped invalid report storage filename during dataset cleanup")

    def _safe_storage_path(self, storage_filename: str) -> Path:
        candidate = (self.storage_dir / storage_filename).resolve()
        if candidate.parent != self.storage_dir.resolve() or candidate.suffix.lower() != ".pdf":
            raise DatasetServiceError(404, "Report storage record is invalid.")
        return candidate

    @staticmethod
    def _validate_report_id(report_id: str) -> None:
        if not _REPORT_ID.fullmatch(report_id):
            raise DatasetServiceError(404, "Report not found.")


report_service = ReportService()
