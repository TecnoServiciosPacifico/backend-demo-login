from sqlalchemy import Column, Integer, String, Boolean
from database import Base
from pydantic import BaseModel
from typing import Optional

# SQLAlchemy Model
class UsuarioDB(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    usuario = Column(String(50), unique=True, index=True, nullable=False)
    contrasena = Column(String(255), nullable=False)
    activo = Column(Boolean, default=True) # 1 para activo, 0 para inactivo

# Pydantic Models for API
class UsuarioBase(BaseModel):
    usuario: str

class UsuarioCreate(UsuarioBase):
    contrasena: str

class UsuarioLogin(UsuarioBase):
    contrasena: str

class UsuarioUpdate(BaseModel):
    usuario: Optional[str] = None
    contrasena: Optional[str] = None
    activo: Optional[bool] = None

class UsuarioResponse(UsuarioBase):
    id: int
    activo: bool

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None
