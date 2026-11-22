from pydantic import BaseModel


class UpazilaNode(BaseModel):
    id: int
    name_bn: str
    name_en: str
    aliases: list[str]


class DistrictNode(BaseModel):
    id: int
    name_bn: str
    name_en: str
    aliases: list[str]
    upazilas: list[UpazilaNode] = []


class DivisionNode(BaseModel):
    id: int
    name_bn: str
    name_en: str
    aliases: list[str]
    districts: list[DistrictNode] = []


class LocationTreeResponse(BaseModel):
    divisions: list[DivisionNode]
