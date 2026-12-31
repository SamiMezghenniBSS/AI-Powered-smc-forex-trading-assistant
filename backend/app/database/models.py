from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class AnalysisRunRecord(Base):
    __tablename__ = "analysis_runs"
    __table_args__ = (
        Index("ix_analysis_runs_created_at", "created_at"),
        Index("ix_analysis_runs_symbol_created_at", "symbol", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    broker_symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class ScanRunRecord(Base):
    __tablename__ = "scan_runs"
    __table_args__ = (Index("ix_scan_runs_completed_at", "completed_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    results_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    setups_detected: Mapped[int] = mapped_column(nullable=False)


class SetupRecord(Base):
    __tablename__ = "setups"
    __table_args__ = (
        Index("ix_setups_symbol_status", "symbol", "status"),
        Index("ix_setups_detected_at", "detected_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    symbol: Mapped[str] = mapped_column(String(6), nullable=False)
    broker_symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    proposal_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    risk_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    risk_assessment_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    risk_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    analysis_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="SET NULL"),
        nullable=True,
    )


class SetupStatusEventRecord(Base):
    __tablename__ = "setup_status_events"
    __table_args__ = (
        Index("ix_setup_status_events_setup_happened", "setup_id", "happened_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    setup_id: Mapped[str] = mapped_column(
        ForeignKey("setups.id", ondelete="CASCADE"),
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    happened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    proposal_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    risk_assessment_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    analysis_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="SET NULL"),
        nullable=True,
    )


class WatchlistRecord(Base):
    __tablename__ = "scanner_watchlist"

    symbol: Mapped[str] = mapped_column(String(6), primary_key=True)
    broker_symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
