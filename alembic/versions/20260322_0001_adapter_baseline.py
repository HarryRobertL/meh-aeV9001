"""adapter baseline schema

Revision ID: 20260322_0001
Revises:
Create Date: 2026-03-22 13:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20260322_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "engine_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_engine_events_event_id", "engine_events", ["event_id"], unique=True)
    op.create_index("ix_engine_events_event_type", "engine_events", ["event_type"])
    op.create_index("ix_engine_events_created_at", "engine_events", ["created_at"])

    op.create_table(
        "live_trades",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("trade_id", sa.String(length=64), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("strategy", sa.String(length=64), nullable=False),
        sa.Column("side", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("size", sa.Float(), nullable=False),
        sa.Column("exchange", sa.String(length=128), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_live_trades_trade_id", "live_trades", ["trade_id"], unique=True)
    op.create_index("ix_live_trades_strategy", "live_trades", ["strategy"])
    op.create_index("ix_live_trades_status", "live_trades", ["status"])
    op.create_index("ix_live_trades_timestamp", "live_trades", ["timestamp"])
    op.create_index("ix_live_trades_updated_at", "live_trades", ["updated_at"])

    op.create_table(
        "trade_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("trade_id", sa.String(length=64), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("strategy", sa.String(length=64), nullable=False),
        sa.Column("side", sa.String(length=16), nullable=False),
        sa.Column("result", sa.String(length=32), nullable=False),
        sa.Column("pnl", sa.Float(), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("size", sa.Float(), nullable=False),
        sa.Column("exchange", sa.String(length=128), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("execution_duration_ms", sa.Integer(), nullable=True),
        sa.Column("balance_after", sa.Float(), nullable=True),
        sa.Column("raw_event", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_trade_logs_trade_id", "trade_logs", ["trade_id"])
    op.create_index("ix_trade_logs_strategy", "trade_logs", ["strategy"])
    op.create_index("ix_trade_logs_result", "trade_logs", ["result"])
    op.create_index("ix_trade_logs_opened_at", "trade_logs", ["opened_at"])
    op.create_index("ix_trade_logs_created_at", "trade_logs", ["created_at"])

    op.create_table(
        "patricia_state_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("current_focus", sa.String(length=64), nullable=False),
        sa.Column("active_modules", sa.JSON(), nullable=False),
        sa.Column("last_decision", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_patricia_state_history_state", "patricia_state_history", ["state"])
    op.create_index("ix_patricia_state_history_current_focus", "patricia_state_history", ["current_focus"])
    op.create_index("ix_patricia_state_history_updated_at", "patricia_state_history", ["updated_at"])

    op.create_table(
        "strategy_states",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("strategy_id", sa.String(length=64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("last_result", sa.String(length=32), nullable=True),
        sa.Column("trades", sa.Integer(), nullable=False),
        sa.Column("pnl", sa.Float(), nullable=False),
        sa.Column("success_rate", sa.Float(), nullable=False),
        sa.Column("updated_by", sa.String(length=32), nullable=False),
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("strategy_id", name="uq_strategy_states_strategy_id"),
    )
    op.create_index("ix_strategy_states_strategy_id", "strategy_states", ["strategy_id"])
    op.create_index("ix_strategy_states_last_updated", "strategy_states", ["last_updated"])

    op.create_table(
        "strategy_state_changes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("strategy_id", sa.String(length=64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_strategy_state_changes_strategy_id", "strategy_state_changes", ["strategy_id"])
    op.create_index("ix_strategy_state_changes_changed_at", "strategy_state_changes", ["changed_at"])

    op.create_table(
        "engine_lifecycle",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("running", sa.Boolean(), nullable=False),
        sa.Column("message", sa.String(length=256), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_engine_lifecycle_action", "engine_lifecycle", ["action"])
    op.create_index("ix_engine_lifecycle_created_at", "engine_lifecycle", ["created_at"])

    op.create_table(
        "risk_policy",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("singleton_key", sa.String(length=16), nullable=False),
        sa.Column("kill_switch_enabled", sa.Boolean(), nullable=False),
        sa.Column("max_open_trades", sa.Integer(), nullable=False),
        sa.Column("max_daily_loss", sa.Float(), nullable=False),
        sa.Column("max_notional_per_trade", sa.Float(), nullable=False),
        sa.Column("max_warnings_before_halt", sa.Integer(), nullable=False),
        sa.Column("updated_by", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_risk_policy_singleton_key", "risk_policy", ["singleton_key"], unique=True)
    op.create_index("ix_risk_policy_updated_at", "risk_policy", ["updated_at"])

    op.create_table(
        "risk_incidents",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("incident_type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_risk_incidents_incident_type", "risk_incidents", ["incident_type"])
    op.create_index("ix_risk_incidents_created_at", "risk_incidents", ["created_at"])

    op.create_table(
        "request_metrics",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("route", sa.String(length=128), nullable=False),
        sa.Column("method", sa.String(length=8), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_request_metrics_route", "request_metrics", ["route"])
    op.create_index("ix_request_metrics_method", "request_metrics", ["method"])
    op.create_index("ix_request_metrics_status_code", "request_metrics", ["status_code"])
    op.create_index("ix_request_metrics_created_at", "request_metrics", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_request_metrics_created_at", table_name="request_metrics")
    op.drop_index("ix_request_metrics_status_code", table_name="request_metrics")
    op.drop_index("ix_request_metrics_method", table_name="request_metrics")
    op.drop_index("ix_request_metrics_route", table_name="request_metrics")
    op.drop_table("request_metrics")

    op.drop_index("ix_risk_incidents_created_at", table_name="risk_incidents")
    op.drop_index("ix_risk_incidents_incident_type", table_name="risk_incidents")
    op.drop_table("risk_incidents")

    op.drop_index("ix_risk_policy_updated_at", table_name="risk_policy")
    op.drop_index("ix_risk_policy_singleton_key", table_name="risk_policy")
    op.drop_table("risk_policy")

    op.drop_index("ix_engine_lifecycle_created_at", table_name="engine_lifecycle")
    op.drop_index("ix_engine_lifecycle_action", table_name="engine_lifecycle")
    op.drop_table("engine_lifecycle")

    op.drop_index("ix_strategy_state_changes_changed_at", table_name="strategy_state_changes")
    op.drop_index("ix_strategy_state_changes_strategy_id", table_name="strategy_state_changes")
    op.drop_table("strategy_state_changes")

    op.drop_index("ix_strategy_states_last_updated", table_name="strategy_states")
    op.drop_index("ix_strategy_states_strategy_id", table_name="strategy_states")
    op.drop_table("strategy_states")

    op.drop_index("ix_patricia_state_history_updated_at", table_name="patricia_state_history")
    op.drop_index("ix_patricia_state_history_current_focus", table_name="patricia_state_history")
    op.drop_index("ix_patricia_state_history_state", table_name="patricia_state_history")
    op.drop_table("patricia_state_history")

    op.drop_index("ix_trade_logs_created_at", table_name="trade_logs")
    op.drop_index("ix_trade_logs_opened_at", table_name="trade_logs")
    op.drop_index("ix_trade_logs_result", table_name="trade_logs")
    op.drop_index("ix_trade_logs_strategy", table_name="trade_logs")
    op.drop_index("ix_trade_logs_trade_id", table_name="trade_logs")
    op.drop_table("trade_logs")

    op.drop_index("ix_live_trades_updated_at", table_name="live_trades")
    op.drop_index("ix_live_trades_timestamp", table_name="live_trades")
    op.drop_index("ix_live_trades_status", table_name="live_trades")
    op.drop_index("ix_live_trades_strategy", table_name="live_trades")
    op.drop_index("ix_live_trades_trade_id", table_name="live_trades")
    op.drop_table("live_trades")

    op.drop_index("ix_engine_events_created_at", table_name="engine_events")
    op.drop_index("ix_engine_events_event_type", table_name="engine_events")
    op.drop_index("ix_engine_events_event_id", table_name="engine_events")
    op.drop_table("engine_events")
