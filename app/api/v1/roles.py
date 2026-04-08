from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.dependencies import get_db
from app.models.user import User, Role
from app.schemas.roles import RoleCreate, RoleOut, AssignRoleBody
from app.core.security import get_current_user, require_permission

router = APIRouter(tags=["Roles & Permissions"])

@router.post("/roles/create", response_model=RoleOut, status_code=201)
def create_role(body: RoleCreate, db: Session = Depends(get_db),
                _=Depends(require_permission("full_access"))):
    if db.query(Role).filter(Role.name == body.name).first():
        raise HTTPException(400, "Role already exists")
    role = Role(**body.dict())
    db.add(role); db.commit(); db.refresh(role)
    return role

@router.post("/users/assign-role")
def assign_role(body: AssignRoleBody, db: Session = Depends(get_db),
                _=Depends(require_permission("full_access"))):
    user = db.query(User).filter(User.id == body.user_id).first()
    if not user: raise HTTPException(404, "User not found")
    role = db.query(Role).filter(Role.name == body.role_name).first()
    if not role: raise HTTPException(404, f"Role '{body.role_name}' not found")
    if role not in user.roles:
        user.roles.append(role); db.commit()
    return {"message": f"Role '{body.role_name}' assigned to '{user.username}'"}

@router.get("/users/{user_id}/roles")
def get_user_roles(user_id: str, db: Session = Depends(get_db),
                   _=Depends(get_current_user)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    return {"user_id": user_id, "username": user.username,
            "roles": [r.name for r in user.roles]}

@router.get("/users/{user_id}/permissions")
def get_user_permissions(user_id: str, db: Session = Depends(get_db),
                         _=Depends(get_current_user)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    perms = set()
    for role in user.roles:
        if role.permissions:
            perms.update(p.strip() for p in role.permissions.split(","))
    return {"user_id": user_id, "username": user.username,
            "permissions": sorted(list(perms))}