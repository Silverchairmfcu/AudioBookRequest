import html
import re
from datetime import UTC, datetime, timedelta

from aiohttp import ClientSession
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session

from app.internal.audible.types import (
    AudibleProduct,
    audible_region_type,
    audible_regions,
    get_region_from_settings,
)
from app.internal.models import BookDetail
from app.util.log import logger

DETAIL_TTL = timedelta(days=7)

_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")


def strip_html(raw: str | None) -> str | None:
    if not raw:
        return None
    text = _TAG_RE.sub(" ", raw)
    text = html.unescape(text)
    text = _SPACE_RE.sub(" ", text).strip()
    return text or None


class _SeriesEntry(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]

    title: str | None = None
    sequence: str | None = None


class _CategoryStep(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]

    name: str


class _CategoryLadder(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]

    ladder: list[_CategoryStep] = []


class AudibleProductDetail(AudibleProduct):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]

    publisher_summary: str | None = None
    short_summary: str | None = None
    short_description: str | None = None
    merchandising_summary: str | None = None
    series: list[_SeriesEntry] = Field(default_factory=list)
    category_ladders: list[_CategoryLadder] = Field(default_factory=list)

    def summary_text(self) -> str | None:
        for raw in (
            self.publisher_summary,
            self.short_summary,
            self.short_description,
            self.merchandising_summary,
        ):
            text = strip_html(raw)
            if text:
                return text
        return None

    def series_list(self) -> list[dict[str, str]]:
        entries: list[dict[str, str]] = []
        for entry in self.series:
            if entry.title:
                entries.append({"title": entry.title, "sequence": entry.sequence or ""})
        return entries

    def category_list(self) -> list[str]:
        entries: list[tuple[str, str]] = []
        seen_leaf: set[str] = set()
        for ladder in self.category_ladders:
            names = [step.name for step in ladder.ladder if step.name]
            if not names:
                continue
            leaf = names[-1]
            if leaf in seen_leaf:
                continue
            seen_leaf.add(leaf)
            entries.append((leaf, " / ".join(names)))
        leaves = [leaf.lower() for leaf, _ in entries]
        return [
            path
            for leaf, path in entries
            if not any(
                other != leaf.lower() and leaf.lower() in other for other in leaves
            )
        ]


class AudibleDetailResponse(BaseModel):
    model_config: ConfigDict = ConfigDict(extra="ignore")  # pyright: ignore[reportIncompatibleVariableOverride]

    product: AudibleProductDetail


async def fetch_book_detail(
    client_session: ClientSession,
    asin: str,
    audible_region: audible_region_type | None = None,
) -> AudibleProductDetail | None:
    if audible_region is None:
        audible_region = get_region_from_settings()
    base_url = f"https://api.audible{audible_regions[audible_region]}/1.0/catalog/products/{asin}"
    params = {
        "response_groups": "product_desc,series,category_ladders,media",
    }
    try:
        async with client_session.get(base_url, params=params) as response:
            response.raise_for_status()
            payload = AudibleDetailResponse.model_validate(await response.json())
            return payload.product
    except Exception as e:
        logger.debug(
            "Failed to fetch book detail from Audible", asin=asin, error=str(e)
        )
        return None


def _is_fresh(fetched_at: datetime) -> bool:
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=UTC)
    return datetime.now(UTC) - fetched_at < DETAIL_TTL


async def get_book_detail(
    session: Session,
    client_session: ClientSession,
    asin: str,
    audible_region: audible_region_type | None = None,
) -> BookDetail | None:
    cached = session.get(BookDetail, asin)
    if cached and _is_fresh(cached.fetched_at):
        return cached

    product = await fetch_book_detail(client_session, asin, audible_region)
    if product is None:
        # Serve stale data (if any) instead of an empty sheet when Audible fails.
        return cached

    detail = cached or BookDetail(asin=asin)
    detail.summary = product.summary_text()
    detail.series = product.series_list()
    detail.categories = product.category_list()
    detail.fetched_at = datetime.now(UTC)
    session.add(detail)
    session.commit()
    session.refresh(detail)
    return detail
