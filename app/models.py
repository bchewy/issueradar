"""Pydantic request/response models and enumerations for the search API."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator


class SearchType(StrEnum):
    """Type of GitHub item to search for."""

    issue = "issue"
    pr = "pr"
    both = "both"


class SearchState(StrEnum):
    """Filter for the open/closed state of GitHub items."""

    open = "open"
    closed = "closed"
    all = "all"


class SortBy(StrEnum):
    """Sort field for search results."""

    updated = "updated"
    created = "created"


class SortOrder(StrEnum):
    """Sort direction for search results."""

    desc = "desc"
    asc = "asc"


class SearchRequest(BaseModel):
    """Incoming request body for the ``/v1/search`` endpoint.

    Exactly one of ``repo`` or ``repos`` must be provided.  The validator
    normalizes inputs, deduplicates repositories, and collapses whitespace in
    the query and context fields.
    """

    repo: str | None = None
    repos: list[str] | None = None
    query: str = Field(min_length=1)
    context: str | None = None

    type: SearchType = SearchType.both
    state: SearchState = SearchState.all

    labels_include: list[str] = Field(default_factory=list)
    labels_exclude: list[str] = Field(default_factory=list)

    limit: int = Field(default=10, ge=1, le=50)
    candidate_pool: int = Field(default=30, ge=1, le=100)

    include_comments: bool = True
    include_pr_files: bool = False

    sort: SortBy = SortBy.updated
    order: SortOrder = SortOrder.desc

    @model_validator(mode="after")
    def validate_repo_inputs(self) -> "SearchRequest":
        """Normalize and validate the ``repo`` / ``repos`` fields.

        Raises:
            ValueError: If both or neither of ``repo`` and ``repos`` are given,
                if no valid repos remain after normalization, or if any repo
                string is not in ``owner/repo`` format.
        """
        has_repo = bool(self.repo)
        has_repos = bool(self.repos)
        if has_repo == has_repos:
            raise ValueError("Provide exactly one of `repo` or `repos`.")

        normalized_repos: list[str] = []
        if self.repo:
            normalized_repos = [self.repo.strip()]
        elif self.repos:
            normalized_repos = [repo.strip() for repo in self.repos if repo and repo.strip()]

        deduped = []
        seen = set()
        for repo in normalized_repos:
            if repo not in seen:
                seen.add(repo)
                deduped.append(repo)

        if not deduped:
            raise ValueError("At least one repo must be provided.")

        for repo in deduped:
            if repo.count("/") != 1:
                raise ValueError(f"Invalid repo format: {repo}. Use owner/repo.")

        self.repos = deduped
        self.repo = deduped[0] if len(deduped) == 1 else None

        self.query = " ".join(self.query.split())
        if self.context:
            self.context = "\n".join(line.strip() for line in self.context.splitlines() if line.strip())

        self.labels_include = [label.strip() for label in self.labels_include if label.strip()]
        self.labels_exclude = [label.strip() for label in self.labels_exclude if label.strip()]

        return self


class ResultSignals(BaseModel):
    """Structured signals extracted from a search result (versions, OS, errors)."""

    versions: list[str] = Field(default_factory=list)
    os: list[str] = Field(default_factory=list)
    error_codes: list[str] = Field(default_factory=list)
    stack_frames: list[str] = Field(default_factory=list)


class SearchResultItem(BaseModel):
    """A single ranked search result returned to the client."""

    type: SearchType
    number: int
    title: str
    url: str

    state: str
    labels: list[str]
    author: str | None
    created_at: str | None
    updated_at: str | None

    relevance_score: int = Field(ge=0, le=100)
    summary: str
    why_relevant: list[str] = Field(default_factory=list)
    signals: ResultSignals = Field(default_factory=ResultSignals)


class SearchMeta(BaseModel):
    """Metadata about a search operation (timing, caching, rate limits)."""

    rate_limit: dict[str, Any] = Field(default_factory=dict)
    cached: bool = False
    took_ms: int = 0
    warnings: list[str] = Field(default_factory=list)
    rate_limited: bool = False
    total_found: int = 0
    candidates_searched: int = 0


class SearchResponse(BaseModel):
    """Top-level response for the ``/v1/search`` endpoint."""

    results: list[SearchResultItem]
    meta: SearchMeta


class RepoValidateRequest(BaseModel):
    """Request body for the ``/v1/repos/validate`` endpoint.

    Exactly one of ``repo`` or ``repos`` must be provided.
    """

    repo: str | None = None
    repos: list[str] | None = None

    @model_validator(mode="after")
    def validate_repo_inputs(self) -> "RepoValidateRequest":
        """Normalize and validate the ``repo`` / ``repos`` fields.

        Raises:
            ValueError: If both or neither of ``repo`` and ``repos`` are given,
                if no valid repos remain, or if the format is incorrect.
        """
        has_repo = bool(self.repo)
        has_repos = bool(self.repos)
        if has_repo == has_repos:
            raise ValueError("Provide exactly one of `repo` or `repos`.")

        normalized_repos: list[str] = []
        if self.repo:
            normalized_repos = [self.repo.strip()]
        elif self.repos:
            normalized_repos = [repo.strip() for repo in self.repos if repo and repo.strip()]

        deduped = []
        seen = set()
        for repo in normalized_repos:
            if repo not in seen:
                seen.add(repo)
                deduped.append(repo)

        if not deduped:
            raise ValueError("At least one repo must be provided.")

        for repo in deduped:
            if repo.count("/") != 1:
                raise ValueError(f"Invalid repo format: {repo}. Use owner/repo.")

        self.repos = deduped
        self.repo = deduped[0] if len(deduped) == 1 else None
        return self


class RepoValidationResult(BaseModel):
    """Validation outcome for a single repository."""

    repo: str
    exists: bool
    accessible: bool
    private: bool | None = None
    default_branch: str | None = None
    reason: str | None = None


class RepoValidateResponse(BaseModel):
    """Top-level response for the ``/v1/repos/validate`` endpoint."""

    results: list[RepoValidationResult]
    warnings: list[str] = Field(default_factory=list)
