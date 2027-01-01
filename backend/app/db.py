from contextvars import ContextVar
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint,
                        event)
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session as SyncSession, mapped_column, with_loader_criteria

from .config import DATABASE_URL


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)

# Hozir qaysi kanal uchun ishlayapmiz. O'rnatilgan bo'lsa, kanalga tegishli jadvallarga
# har bir so'rovda "faqat shu kanal" sharti avtomatik qo'shiladi (pastdagi hodisalar).
current_channel: ContextVar[int | None] = ContextVar("current_channel", default=None)


class Base(DeclarativeBase):
    pass


class Setting(Base):
    """Ichki holat (oxirgi yig'ish vaqti va h.k.). Kalit: "_c{kanal}:nom"."""
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[object] = mapped_column(JSON, nullable=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(120), unique=True)  # email yoki login
    name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(200), default="")
    is_superadmin: Mapped[bool] = mapped_column(Boolean, default=False)
    blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)  # bot, AI kalitlari (shifrlangan)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Channel(Base):
    __tablename__ = "channels"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)  # nom, havolalar, jadval, logo
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Owned:
    """Kanalga tegishli jadval."""
    channel_id: Mapped[int] = mapped_column(ForeignKey("channels.id", ondelete="CASCADE"), index=True)


class Source(Owned, Base):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("channel_id", "url"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    url: Mapped[str] = mapped_column(String(1000))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class News(Owned, Base):
    __tablename__ = "news"
    __table_args__ = (UniqueConstraint("channel_id", "url"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), nullable=True
    )
    source_name: Mapped[str] = mapped_column(String(120), default="")
    url: Mapped[str] = mapped_column(String(1000))
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # new -> scored | skipped -> used
    status: Mapped[str] = mapped_column(String(20), default="new", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Post(Owned, Base):
    __tablename__ = "posts"
    id: Mapped[int] = mapped_column(primary_key=True)
    news_id: Mapped[int | None] = mapped_column(
        ForeignKey("news.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(20), default="news")  # news | poll | digest
    title: Mapped[str] = mapped_column(String(300), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    image_file: Mapped[str | None] = mapped_column(String(300), nullable=True)
    image_prompt: Mapped[str] = mapped_column(Text, default="")
    poll: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # pending | approved | published | rejected | failed | expired
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class Stat(Owned, Base):
    __tablename__ = "stats"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    subscribers: Mapped[int] = mapped_column(Integer)


@event.listens_for(SyncSession, "do_orm_execute")
def _only_current_channel(state):
    cid = current_channel.get()
    if cid is not None and (state.is_select or state.is_update or state.is_delete) \
            and not state.is_column_load and not state.is_relationship_load:
        state.statement = state.statement.options(
            with_loader_criteria(Owned, lambda cls: cls.channel_id == cid, include_aliases=True)
        )


@event.listens_for(SyncSession, "before_flush")
def _stamp_channel(session, ctx, instances):
    cid = current_channel.get()
    for obj in session.new:
        if isinstance(obj, Owned) and obj.channel_id is None:
            if cid is None:
                raise RuntimeError(f"{type(obj).__name__} uchun kanal tanlanmagan")
            obj.channel_id = cid


async def init_db() -> None:
    from .migrate import migrate

    await migrate(engine)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    from .migrate import bootstrap

    await bootstrap()
