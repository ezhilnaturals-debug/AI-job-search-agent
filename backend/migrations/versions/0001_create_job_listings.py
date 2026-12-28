"""Create normalized job listings table."""
from alembic import op
import sqlalchemy as sa

revision = "0001_job_listings"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "job_listings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("company", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("location", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("salary", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("posted_at", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("source", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("tags", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("url", name="uq_job_listings_url"),
    )
    op.create_index("ix_job_listings_source", "job_listings", ["source"])
    op.create_index("ix_job_listings_location", "job_listings", ["location"])
    op.create_index("ix_job_listings_date", "job_listings", ["posted_at"])

def downgrade():
    op.drop_index("ix_job_listings_date", table_name="job_listings")
    op.drop_index("ix_job_listings_location", table_name="job_listings")
    op.drop_index("ix_job_listings_source", table_name="job_listings")
    op.drop_table("job_listings")
