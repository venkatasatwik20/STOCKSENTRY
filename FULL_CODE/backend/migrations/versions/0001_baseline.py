"""baseline: StockSentry v1 tables and R1 tables

Revision ID: 0001_baseline
Revises: (none)
Create Date: 2026-12-17 18:04:04.761639
"""
from alembic import op
import sqlalchemy as sa


revision = '0001_baseline'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('analysis_runs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('snapshot_date', sa.Date(), nullable=False),
    sa.Column('source_filename', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('rows_received', sa.Integer(), nullable=False),
    sa.Column('rows_rejected', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('dev_labels',
    sa.Column('store_id', sa.String(length=16), nullable=False),
    sa.Column('sku_id', sa.String(length=16), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('label_type', sa.String(length=12), nullable=False),
    sa.Column('episode_id', sa.String(length=16), nullable=False),
    sa.PrimaryKeyConstraint('store_id', 'sku_id', 'date')
    )
    op.create_table('model_runs',
    sa.Column('run_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('model_version', sa.String(length=40), nullable=False),
    sa.Column('data_last_day', sa.Date(), nullable=False),
    sa.Column('dev_precision_at_20', sa.Float(), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.PrimaryKeyConstraint('run_id')
    )
    op.create_table('settings',
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('value', sa.String(length=255), nullable=False),
    sa.PrimaryKeyConstraint('key')
    )
    op.create_table('skus',
    sa.Column('sku_id', sa.String(length=16), nullable=False),
    sa.Column('sku_name', sa.String(length=160), nullable=False),
    sa.Column('category', sa.String(length=60), nullable=False),
    sa.Column('sub_category', sa.String(length=60), nullable=False),
    sa.Column('brand', sa.String(length=60), nullable=False),
    sa.Column('pack_size', sa.String(length=30), nullable=False),
    sa.Column('unit_price_inr', sa.Float(), nullable=False),
    sa.Column('unit_cost_inr', sa.Float(), nullable=False),
    sa.Column('unit_margin_inr', sa.Float(), nullable=False),
    sa.Column('shelf_life_class', sa.String(length=10), nullable=False),
    sa.Column('case_pack', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('sku_id')
    )
    with op.batch_alter_table('skus', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_skus_category'), ['category'], unique=False)

    op.create_table('stores',
    sa.Column('store_id', sa.String(length=16), nullable=False),
    sa.Column('store_name', sa.String(length=120), nullable=False),
    sa.Column('format', sa.String(length=16), nullable=False),
    sa.Column('size_sqft', sa.Integer(), nullable=False),
    sa.Column('city', sa.String(length=60), nullable=False),
    sa.Column('state', sa.String(length=60), nullable=False),
    sa.Column('city_tier', sa.SmallInteger(), nullable=False),
    sa.Column('region', sa.String(length=16), nullable=False),
    sa.Column('opening_date', sa.Date(), nullable=False),
    sa.Column('label_split', sa.String(length=16), nullable=False),
    sa.PrimaryKeyConstraint('store_id')
    )
    op.create_table('daily_inventory',
    sa.Column('store_id', sa.String(length=16), nullable=False),
    sa.Column('sku_id', sa.String(length=16), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('units_sold', sa.Integer(), nullable=False),
    sa.Column('on_hand_eod', sa.Integer(), nullable=True),
    sa.Column('on_promo', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['sku_id'], ['skus.sku_id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['stores.store_id'], ),
    sa.PrimaryKeyConstraint('store_id', 'sku_id', 'date')
    )
    op.create_table('inventory_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('product_id', sa.String(length=64), nullable=False),
    sa.Column('product_name', sa.String(length=255), nullable=False),
    sa.Column('category', sa.String(length=100), nullable=False),
    sa.Column('unit_price', sa.Float(), nullable=False),
    sa.Column('opening_stock', sa.Integer(), nullable=False),
    sa.Column('stock_received', sa.Integer(), nullable=False),
    sa.Column('units_sold', sa.Integer(), nullable=False),
    sa.Column('returns', sa.Integer(), nullable=False),
    sa.Column('transfers_out', sa.Integer(), nullable=False),
    sa.Column('adjustments', sa.Integer(), nullable=False),
    sa.Column('recorded_stock', sa.Integer(), nullable=False),
    sa.Column('shelf_count', sa.Integer(), nullable=False),
    sa.Column('backroom_count', sa.Integer(), nullable=False),
    sa.Column('period_days', sa.Integer(), nullable=False),
    sa.Column('scenario', sa.String(length=255), nullable=False),
    sa.Column('expected_stock', sa.Integer(), nullable=False),
    sa.Column('record_gap', sa.Integer(), nullable=False),
    sa.Column('physical_stock', sa.Integer(), nullable=False),
    sa.Column('unaccounted_units', sa.Integer(), nullable=False),
    sa.Column('sales_velocity', sa.Float(), nullable=False),
    sa.Column('value_at_risk', sa.Float(), nullable=False),
    sa.Column('finding', sa.String(length=40), nullable=False),
    sa.Column('flags', sa.Text(), nullable=False),
    sa.Column('score', sa.Integer(), nullable=False),
    sa.Column('priority', sa.String(length=10), nullable=False),
    sa.Column('score_breakdown', sa.Text(), nullable=False),
    sa.Column('reasons', sa.Text(), nullable=False),
    sa.Column('recommended_action', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['run_id'], ['analysis_runs.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('inventory_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_inventory_items_finding'), ['finding'], unique=False)
        batch_op.create_index(batch_op.f('ix_inventory_items_product_id'), ['product_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_inventory_items_run_id'), ['run_id'], unique=False)
        batch_op.create_index('ux_items_run_product', ['run_id', 'product_id'], unique=True)

    op.create_table('shelf_flags',
    sa.Column('flag_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('store_id', sa.String(length=16), nullable=False),
    sa.Column('sku_id', sa.String(length=16), nullable=False),
    sa.Column('rank', sa.SmallInteger(), nullable=False),
    sa.Column('confidence', sa.Float(), nullable=False),
    sa.Column('reason', sa.Text(), nullable=False),
    sa.Column('predicted_type', sa.String(length=12), nullable=False),
    sa.Column('p_phantom', sa.Float(), nullable=False),
    sa.Column('p_misplaced', sa.Float(), nullable=False),
    sa.Column('p_delisted', sa.Float(), nullable=False),
    sa.Column('days_without_sale', sa.Integer(), nullable=False),
    sa.Column('system_on_hand', sa.Integer(), nullable=False),
    sa.Column('usual_daily_sales', sa.Float(), nullable=True),
    sa.Column('margin_at_risk_per_day_inr', sa.Float(), nullable=False),
    sa.Column('window', sa.String(length=8), nullable=False),
    sa.ForeignKeyConstraint(['run_id'], ['model_runs.run_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['sku_id'], ['skus.sku_id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['stores.store_id'], ),
    sa.PrimaryKeyConstraint('flag_id'),
    sa.UniqueConstraint('run_id', 'date', 'store_id', 'sku_id', name='uq_flag')
    )
    with op.batch_alter_table('shelf_flags', schema=None) as batch_op:
        batch_op.create_index('ix_flag_store_date', ['store_id', 'date', 'rank'], unique=False)
        batch_op.create_index(batch_op.f('ix_shelf_flags_run_id'), ['run_id'], unique=False)

    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('full_name', sa.String(length=120), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('store_id', sa.String(length=16), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('tokens_valid_after', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['stores.store_id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_users_email'), ['email'], unique=True)

    op.create_table('alerts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('item_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('resolution', sa.String(length=40), nullable=True),
    sa.Column('note', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['item_id'], ['inventory_items.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_alerts_item_id'), ['item_id'], unique=True)

    op.create_table('stock_entries',
    sa.Column('entry_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('store_id', sa.String(length=16), nullable=False),
    sa.Column('sku_id', sa.String(length=16), nullable=False),
    sa.Column('business_date', sa.Date(), nullable=False),
    sa.Column('entry_type', sa.String(length=20), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('on_hand_before', sa.Integer(), nullable=True),
    sa.Column('on_hand_after', sa.Integer(), nullable=True),
    sa.Column('reason_code', sa.String(length=30), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('source', sa.String(length=20), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['sku_id'], ['skus.sku_id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['stores.store_id'], ),
    sa.PrimaryKeyConstraint('entry_id')
    )
    with op.batch_alter_table('stock_entries', schema=None) as batch_op:
        batch_op.create_index('ix_entry_store_sku_date', ['store_id', 'sku_id', 'business_date'], unique=False)

    op.create_table('shelf_checks',
    sa.Column('check_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('flag_id', sa.Integer(), nullable=True),
    sa.Column('store_id', sa.String(length=16), nullable=False),
    sa.Column('sku_id', sa.String(length=16), nullable=False),
    sa.Column('business_date', sa.Date(), nullable=False),
    sa.Column('outcome', sa.String(length=20), nullable=False),
    sa.Column('shelf_count', sa.Integer(), nullable=True),
    sa.Column('backroom_count', sa.Integer(), nullable=True),
    sa.Column('finding', sa.String(length=40), nullable=True),
    sa.Column('stock_entry_id', sa.Integer(), nullable=True),
    sa.Column('reorder_cases', sa.Integer(), nullable=True),
    sa.Column('checked_by', sa.Integer(), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['checked_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['flag_id'], ['shelf_flags.flag_id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['sku_id'], ['skus.sku_id'], ),
    sa.ForeignKeyConstraint(['stock_entry_id'], ['stock_entries.entry_id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['stores.store_id'], ),
    sa.PrimaryKeyConstraint('check_id')
    )
    with op.batch_alter_table('shelf_checks', schema=None) as batch_op:
        batch_op.create_index('ix_check_store_sku_date', ['store_id', 'sku_id', 'business_date'], unique=False)



def downgrade() -> None:
    with op.batch_alter_table('shelf_checks', schema=None) as batch_op:
        batch_op.drop_index('ix_check_store_sku_date')

    op.drop_table('shelf_checks')
    with op.batch_alter_table('stock_entries', schema=None) as batch_op:
        batch_op.drop_index('ix_entry_store_sku_date')

    op.drop_table('stock_entries')
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_alerts_item_id'))

    op.drop_table('alerts')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_users_email'))

    op.drop_table('users')
    with op.batch_alter_table('shelf_flags', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_shelf_flags_run_id'))
        batch_op.drop_index('ix_flag_store_date')

    op.drop_table('shelf_flags')
    with op.batch_alter_table('inventory_items', schema=None) as batch_op:
        batch_op.drop_index('ux_items_run_product')
        batch_op.drop_index(batch_op.f('ix_inventory_items_run_id'))
        batch_op.drop_index(batch_op.f('ix_inventory_items_product_id'))
        batch_op.drop_index(batch_op.f('ix_inventory_items_finding'))

    op.drop_table('inventory_items')
    op.drop_table('daily_inventory')
    op.drop_table('stores')
    with op.batch_alter_table('skus', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_skus_category'))

    op.drop_table('skus')
    op.drop_table('settings')
    op.drop_table('model_runs')
    op.drop_table('dev_labels')
    op.drop_table('analysis_runs')
