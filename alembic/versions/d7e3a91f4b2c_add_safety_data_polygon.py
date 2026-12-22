"""add safety_data_polygon table for saved organization polygons

Revision ID: d7e3a91f4b2c
Revises: 9089c85ac3e1
Create Date: 2026-12-06 12:00:00.000000

"""

# revision identifiers, used by Alembic.
revision = 'd7e3a91f4b2c'
down_revision = '9089c85ac3e1'
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa

TABLE = 'safety_data_polygon'


def upgrade():
    op.create_table(
        TABLE,
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('organization_id', sa.BigInteger(), nullable=False),
        sa.Column('created_by', sa.BigInteger(), nullable=True),
        sa.Column('create_date', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('update_date', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['organization_id'], ['organization.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', 'organization_id', name='uq_safety_data_polygon_name_org'),
    )
    op.create_index(
        op.f('ix_safety_data_polygon_organization_id'), TABLE, ['organization_id'], unique=False
    )
    conn = op.get_bind()
    conn.execute(f"SELECT AddGeometryColumn('public','{TABLE}','geom',4326,'POLYGON',2);")
    conn.execute(f"ALTER TABLE {TABLE} ALTER COLUMN geom SET NOT NULL;")
    conn.execute(f"CREATE INDEX idx_{TABLE}_geom ON {TABLE} USING GIST(geom);")


def downgrade():
    op.drop_table(TABLE)
