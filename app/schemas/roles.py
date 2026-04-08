from pydantic import BaseModel
from typing import Optional

class RoleCreate(BaseModel):
    name: str
    description: Optional[str] = None
    permissions: Optional[str] = None   # "view_documents,upload_documents"

class RoleOut(BaseModel):
    id: str; name: str
    description: Optional[str]; permissions: Optional[str]
    class Config: from_attributes = True

class AssignRoleBody(BaseModel):
    user_id: str
    role_name: str