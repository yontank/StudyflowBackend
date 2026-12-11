"""Rename user table to users and require google_sub

Revision ID: abf707864bca
Revises: aec0881a1b2c
Create Date: 2026-12-05 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'abf707864bca'
down_revision = 'aec0881a1b2c'
branch_labels = None
depends_on = None


def upgrade():
    # Accounts left over from email/password login (e.g. the old seeded
    # superuser) have no Google account ID. Login matches on google_sub, so
    # nobody can sign in as them anymore: remove them before requiring it.
    op.execute('DELETE FROM "user" WHERE google_sub IS NULL')
    op.alter_column('user', 'google_sub',
               existing_type=sa.VARCHAR(length=255),
               nullable=False)

    # "user" is a reserved word in Postgres and needs quoting in raw SQL.
    # Postgres keeps foreign keys pointing at the table across a rename.
    op.rename_table('user', 'users')
    # Match the names SQLAlchemy generates for the "users" table, so
    # autogenerate doesn't try to drop and recreate them.
    op.execute('ALTER INDEX ix_user_email RENAME TO ix_users_email')
    op.execute('ALTER TABLE users RENAME CONSTRAINT user_pkey TO users_pkey')
    op.execute(
        'ALTER TABLE users RENAME CONSTRAINT uq_user_google_sub '
        'TO uq_users_google_sub'
    )


def downgrade():
    op.execute(
        'ALTER TABLE users RENAME CONSTRAINT uq_users_google_sub '
        'TO uq_user_google_sub'
    )
    op.execute('ALTER TABLE users RENAME CONSTRAINT users_pkey TO user_pkey')
    op.execute('ALTER INDEX ix_users_email RENAME TO ix_user_email')
    op.rename_table('users', 'user')
    # Rows deleted in upgrade() are not restored.
    op.alter_column('user', 'google_sub',
               existing_type=sa.VARCHAR(length=255),
               nullable=True)
