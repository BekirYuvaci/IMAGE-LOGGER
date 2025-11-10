from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
from passlib.context import CryptContext
import jwt
import base64
import shutil

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Security
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()
SECRET_KEY = os.environ.get('JWT_SECRET', 'your-secret-key-change-in-production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Upload directory
UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

# Models
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    username: str
    avatar: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: User

class Conversation(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str  # 'direct' or 'group'
    name: Optional[str] = None
    participants: List[str]  # user IDs
    created_by: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_message: Optional[str] = None
    last_message_at: Optional[datetime] = None

class ConversationCreate(BaseModel):
    type: str
    name: Optional[str] = None
    participant_ids: List[str]

class Message(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    conversation_id: str
    sender_id: str
    sender_name: str
    content: Optional[str] = None
    file_url: Optional[str] = None
    file_name: Optional[str] = None
    file_type: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    read_by: List[str] = []

class MessageCreate(BaseModel):
    conversation_id: str
    content: Optional[str] = None
    file_url: Optional[str] = None
    file_name: Optional[str] = None
    file_type: Optional[str] = None

# Helper functions
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return User(**user)

# Auth routes
@api_router.post("/auth/register", response_model=Token)
async def register(user_data: UserCreate):
    # Check if user exists
    existing_user = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create user
    user = User(
        email=user_data.email,
        username=user_data.username,
        avatar=f"https://ui-avatars.com/api/?name={user_data.username}&background=random"
    )
    
    user_doc = user.model_dump()
    user_doc['password_hash'] = hash_password(user_data.password)
    user_doc['created_at'] = user_doc['created_at'].isoformat()
    
    await db.users.insert_one(user_doc)
    
    # Create token
    access_token = create_access_token(
        data={"sub": user.id},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    return Token(access_token=access_token, token_type="bearer", user=user)

@api_router.post("/auth/login", response_model=Token)
async def login(user_data: UserLogin):
    user_doc = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if not verify_password(user_data.password, user_doc['password_hash']):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    user = User(**{k: v for k, v in user_doc.items() if k != 'password_hash'})
    
    access_token = create_access_token(
        data={"sub": user.id},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    return Token(access_token=access_token, token_type="bearer", user=user)

@api_router.get("/auth/me", response_model=User)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

# User routes
@api_router.get("/users/search")
async def search_users(q: str, current_user: User = Depends(get_current_user)):
    users = await db.users.find(
        {
            "$or": [
                {"username": {"$regex": q, "$options": "i"}},
                {"email": {"$regex": q, "$options": "i"}}
            ],
            "id": {"$ne": current_user.id}
        },
        {"_id": 0, "password_hash": 0}
    ).to_list(20)
    return users

# Conversation routes
@api_router.post("/conversations", response_model=Conversation)
async def create_conversation(conv_data: ConversationCreate, current_user: User = Depends(get_current_user)):
    # Add current user to participants if not already there
    participants = list(set([current_user.id] + conv_data.participant_ids))
    
    # For direct conversations, check if one already exists
    if conv_data.type == "direct" and len(participants) == 2:
        existing = await db.conversations.find_one(
            {
                "type": "direct",
                "participants": {"$all": participants, "$size": 2}
            },
            {"_id": 0}
        )
        if existing:
            return Conversation(**existing)
    
    conversation = Conversation(
        type=conv_data.type,
        name=conv_data.name,
        participants=participants,
        created_by=current_user.id
    )
    
    conv_doc = conversation.model_dump()
    conv_doc['created_at'] = conv_doc['created_at'].isoformat()
    if conv_doc['last_message_at']:
        conv_doc['last_message_at'] = conv_doc['last_message_at'].isoformat()
    
    await db.conversations.insert_one(conv_doc)
    return conversation

@api_router.get("/conversations", response_model=List[Conversation])
async def get_conversations(current_user: User = Depends(get_current_user)):
    conversations = await db.conversations.find(
        {"participants": current_user.id},
        {"_id": 0}
    ).sort("last_message_at", -1).to_list(100)
    
    # Convert ISO strings back to datetime
    for conv in conversations:
        if isinstance(conv.get('created_at'), str):
            conv['created_at'] = datetime.fromisoformat(conv['created_at'])
        if conv.get('last_message_at') and isinstance(conv['last_message_at'], str):
            conv['last_message_at'] = datetime.fromisoformat(conv['last_message_at'])
    
    # Enrich with participant names for direct chats
    result = []
    for conv in conversations:
        if conv['type'] == 'direct' and not conv.get('name'):
            other_user_id = [p for p in conv['participants'] if p != current_user.id][0]
            other_user = await db.users.find_one({"id": other_user_id}, {"_id": 0, "username": 1})
            if other_user:
                conv['name'] = other_user['username']
        result.append(Conversation(**conv))
    
    return result

@api_router.get("/conversations/{conversation_id}", response_model=Conversation)
async def get_conversation(conversation_id: str, current_user: User = Depends(get_current_user)):
    conv = await db.conversations.find_one(
        {"id": conversation_id, "participants": current_user.id},
        {"_id": 0}
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    if isinstance(conv.get('created_at'), str):
        conv['created_at'] = datetime.fromisoformat(conv['created_at'])
    if conv.get('last_message_at') and isinstance(conv['last_message_at'], str):
        conv['last_message_at'] = datetime.fromisoformat(conv['last_message_at'])
    
    return Conversation(**conv)

# Message routes
@api_router.get("/messages/{conversation_id}", response_model=List[Message])
async def get_messages(conversation_id: str, limit: int = 50, before: Optional[str] = None, current_user: User = Depends(get_current_user)):
    # Verify user is in conversation
    conv = await db.conversations.find_one(
        {"id": conversation_id, "participants": current_user.id}
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    query = {"conversation_id": conversation_id}
    if before:
        query["timestamp"] = {"$lt": before}
    
    messages = await db.messages.find(query, {"_id": 0}).sort("timestamp", -1).limit(limit).to_list(limit)
    
    # Convert ISO strings back to datetime
    for msg in messages:
        if isinstance(msg.get('timestamp'), str):
            msg['timestamp'] = datetime.fromisoformat(msg['timestamp'])
    
    return [Message(**msg) for msg in reversed(messages)]

@api_router.post("/messages", response_model=Message)
async def create_message(msg_data: MessageCreate, current_user: User = Depends(get_current_user)):
    # Verify user is in conversation
    conv = await db.conversations.find_one(
        {"id": msg_data.conversation_id, "participants": current_user.id}
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    message = Message(
        conversation_id=msg_data.conversation_id,
        sender_id=current_user.id,
        sender_name=current_user.username,
        content=msg_data.content,
        file_url=msg_data.file_url,
        file_name=msg_data.file_name,
        file_type=msg_data.file_type,
        read_by=[current_user.id]
    )
    
    msg_doc = message.model_dump()
    msg_doc['timestamp'] = msg_doc['timestamp'].isoformat()
    
    await db.messages.insert_one(msg_doc)
    
    # Update conversation last message
    await db.conversations.update_one(
        {"id": msg_data.conversation_id},
        {
            "$set": {
                "last_message": msg_data.content or "File",
                "last_message_at": message.timestamp.isoformat()
            }
        }
    )
    
    return message

@api_router.get("/messages/poll/{conversation_id}")
async def poll_messages(conversation_id: str, after: Optional[str] = None, current_user: User = Depends(get_current_user)):
    # Verify user is in conversation
    conv = await db.conversations.find_one(
        {"id": conversation_id, "participants": current_user.id}
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    query = {"conversation_id": conversation_id}
    if after:
        query["timestamp"] = {"$gt": after}
    
    messages = await db.messages.find(query, {"_id": 0}).sort("timestamp", 1).to_list(100)
    
    # Convert ISO strings back to datetime
    for msg in messages:
        if isinstance(msg.get('timestamp'), str):
            msg['timestamp'] = datetime.fromisoformat(msg['timestamp'])
    
    return [Message(**msg).model_dump(mode='json') for msg in messages]

# Upload routes
@api_router.post("/upload")
async def upload_file(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    # Generate unique filename
    file_ext = file.filename.split('.')[-1] if '.' in file.filename else ''
    unique_filename = f"{uuid.uuid4()}.{file_ext}"
    file_path = UPLOAD_DIR / unique_filename
    
    # Save file
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Determine file type
    file_type = "file"
    if file.content_type:
        if file.content_type.startswith("image/"):
            file_type = "image"
        elif file.content_type.startswith("video/"):
            file_type = "video"
        elif file.content_type.startswith("audio/"):
            file_type = "audio"
    
    return {
        "file_url": f"/api/uploads/{unique_filename}",
        "file_name": file.filename,
        "file_type": file_type
    }

@api_router.get("/uploads/{filename}")
async def get_upload(filename: str):
    from fastapi.responses import FileResponse
    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path)

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()