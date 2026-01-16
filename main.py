from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from typing import Annotated

import models, auth, database
from database import engine

# Crear tablas al iniciar
models.Base.metadata.create_all(bind=engine)

app = FastAPI()

# Configurar CORS
from fastapi.middleware.cors import CORSMiddleware
origins = [
    "http://localhost:5173",  # Vite default port
    "http://127.0.0.1:5173",
    "http://localhost:5175",
    "http://127.0.0.1:5175",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependencia para obtener la DB
def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

db_dependency = Annotated[Session, Depends(get_db)]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# Verificar si hay usuarios, si no, crear uno por defecto
@app.on_event("startup")
def startup_event():
    db = database.SessionLocal()
    user_count = db.query(models.UsuarioDB).count()
    if user_count == 0:
        print("Creando usuario por defecto: admin / admin")
        hashed_password = auth.get_password_hash("admin")
        db_user = models.UsuarioDB(usuario="admin", contrasena=hashed_password, activo=True)
        db.add(db_user)
        db.commit()
    db.close()

# Función para obtener usuario actual desde el token
async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = auth.jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = models.TokenData(username=username)
    except auth.JWTError:
        raise credentials_exception
    user = db.query(models.UsuarioDB).filter(models.UsuarioDB.usuario == token_data.username).first()
    if user is None:
        raise credentials_exception
    return user

@app.post("/token", response_model=models.Token)
async def login_for_access_token(form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: db_dependency):
    user = db.query(models.UsuarioDB).filter(models.UsuarioDB.usuario == form_data.username).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not auth.verify_password(form_data.password, user.contrasena):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.activo:
         raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is inactive",
        )
    
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.usuario}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me", response_model=models.UsuarioResponse)
async def read_users_me(current_user: Annotated[models.UsuarioDB, Depends(get_current_user)]):
    return current_user

@app.post("/users/", response_model=models.UsuarioResponse)
async def create_user(user: models.UsuarioCreate, db: db_dependency):
    # Solo para pruebas o uso futuro, permite crear más usuarios
    db_user = db.query(models.UsuarioDB).filter(models.UsuarioDB.usuario == user.usuario).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    hashed_password = auth.get_password_hash(user.contrasena)
    new_user = models.UsuarioDB(usuario=user.usuario, contrasena=hashed_password, activo=True)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@app.get("/users/", response_model=list[models.UsuarioResponse])
async def read_users(
    skip: int = 0, 
    limit: int = 100, 
    current_user: Annotated[models.UsuarioDB, Depends(get_current_user)] = None,
    db: db_dependency = None
):
    users = db.query(models.UsuarioDB).offset(skip).limit(limit).all()
    return users

@app.put("/users/{user_id}", response_model=models.UsuarioResponse)
async def update_user(
    user_id: int, 
    user_update: models.UsuarioUpdate, 
    current_user: Annotated[models.UsuarioDB, Depends(get_current_user)] = None,
    db: db_dependency = None
):
    user_db = db.query(models.UsuarioDB).filter(models.UsuarioDB.id == user_id).first()
    if not user_db:
        raise HTTPException(status_code=404, detail="User not found")
        
    if user_update.usuario is not None:
        user_db.usuario = user_update.usuario
    if user_update.contrasena is not None and user_update.contrasena != "":
        user_db.contrasena = auth.get_password_hash(user_update.contrasena)
    if user_update.activo is not None:
        user_db.activo = user_update.activo
        
    db.commit()
    db.refresh(user_db)
    return user_db
