from pydantic import BaseModel, ConfigDict

from app.schemas.person import PersonSummary


class OmniSearchSnippet(BaseModel):
    source: str  # 'name', 'note', 'relationship_note', 'mention_note', 'occupation', 'address', 'institution', etc.
    source_id: str
    text: str

    model_config = ConfigDict(from_attributes=True)


class OmniSearchResultItem(BaseModel):
    person: PersonSummary
    score: float
    total_matches: int
    matched_fields: list[str]
    snippets: list[OmniSearchSnippet]

    model_config = ConfigDict(from_attributes=True)


class OmniSearchResponse(BaseModel):
    query: str
    total: int
    results: list[OmniSearchResultItem]

    model_config = ConfigDict(from_attributes=True)
