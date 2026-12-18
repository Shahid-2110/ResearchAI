import hashlib, hmac, secrets, re
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, Request, Response, Depends
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError
from .database import db
from .config import COOKIE_SECURE

COOKIE = "researchai_session"
ITERATIONS = 600_000
SESSION_SECONDS = 8 * 3600

class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)

def normalized(email):
    email = email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(422, "Enter a valid email address.")
    return email

def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS).hex()

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def session(database, user, response):
    token = secrets.token_urlsafe(32)
    database.sessions.insert_one({"_id":digest(token), "user_id":user["_id"], "expires_at":datetime.now(timezone.utc)+timedelta(seconds=SESSION_SECONDS)})
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, secure=COOKIE_SECURE, samesite="strict", path="/")
    return {"email":user["email"]}

def register(database, credentials, response):
    email=normalized(credentials.email)
    salt=secrets.token_bytes(16)
    user={"_id":secrets.token_hex(16),"email":email,"salt":salt.hex(),"password_hash":password_hash(credentials.password,salt)}
    try:
        database.users.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(409,"An account already exists for that email.")
    return session(database,user,response)

def login(database, credentials, response):
    user=database.users.find_one({"email":normalized(credentials.email)})
    salt=bytes.fromhex(user["salt"]) if user else bytes(16)
    actual=password_hash(credentials.password,salt)
    if not user or not hmac.compare_digest(actual,user["password_hash"]):
        raise HTTPException(401,"Incorrect email or password.")
    return session(database,user,response)

def current_user(request:Request, database=Depends(db)):
    token=request.cookies.get(COOKIE,"")
    if not token or len(token)>256:
        raise HTTPException(401,"Please sign in.")
    row=database.sessions.find_one({"_id":digest(token),"expires_at":{"$gt":datetime.now(timezone.utc)}})
    user=database.users.find_one({"_id":row["user_id"]}) if row else None
    if not user:
        raise HTTPException(401,"Session expired. Please sign in again.")
    return user

def logout(request,response,database):
    token=request.cookies.get(COOKIE)
    if token: database.sessions.delete_one({"_id":digest(token)})
    response.delete_cookie(COOKIE,path="/",secure=COOKIE_SECURE,httponly=True,samesite="strict")
    return {"signed_out":True}
