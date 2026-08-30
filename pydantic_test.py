from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum

class BudgetConstraintType(str, Enum):
    HARD_CAP = "hard_budget_cap"
    SOFT_TARGET = "soft_budget_target"
    UNKNOWN = "unknown"

class RecommendRequest(BaseModel):
    budget_type: str | None = Field(default=None)

class StructuredBrief(BaseModel):
    budget_type: Optional[BudgetConstraintType] = None

req = RecommendRequest(budget_type="hard_budget_cap")
dump = req.model_dump()
print('Dump:', dump)

brief = StructuredBrief(**dump)
print('Brief Type:', type(brief.budget_type))
print('Equals HARD_CAP:', brief.budget_type == BudgetConstraintType.HARD_CAP)
