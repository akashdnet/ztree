from pydantic import BaseModel, ConfigDict


class RelationTypeResponse(BaseModel):
    code: str
    category: str
    label_bn: str
    label_en: str
    inverse_code: str | None = None
    is_symmetric: bool
    family_kind: str | None = None
    sign: int

    model_config = ConfigDict(from_attributes=True)
