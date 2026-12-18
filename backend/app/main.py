from fastapi.security import APIKeyHeader
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Request, Response
from fastapi.responses import JSONResponse
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from typing import Literal
from pymongo.errors import PyMongoError
import httpx
from .config import MAX_BYTES, OPENAI_API_KEY
from .database import db, initialize, save, library, delete
from .auth import Credentials, register, login, logout, current_user
from .services.pdf_parser import parse_pdf
from .services.summarizer import summarize
from .services.cloud_ai import cloud_summary
from .services.citations import lookup, format_citation

researchai_header = APIKeyHeader(
    name="X-ResearchAI",
    auto_error=False
)

app = FastAPI(
    title="ResearchAI",
    dependencies=[Depends(researchai_header)]
)
@app.middleware("http")
async def protect(request:Request, call_next):
    if request.url.path.startswith("/api/") and request.method not in ("GET","HEAD","OPTIONS"):
        if request.headers.get("X-ResearchAI")!="1":
            return JSONResponse({"detail":"Missing application request header."},403)
    response=await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    return response

@app.exception_handler(PyMongoError)
async def database_error(request, exc):
    print("MongoDB Error:", type(exc).__name__)
    print("Error Code:", getattr(exc, "code", None))

    return JSONResponse(
        status_code=503,
        content={"detail": "Database unavailable."}
    )
@app.get("/api/health")
def health(database=Depends(db)):
    database.command("ping")
    return {"status":"healthy","database":"mongodb"}

@app.get("/api/config")
def config(): return {"cloud_ai":bool(OPENAI_API_KEY)}

@app.post("/api/auth/register",status_code=201)
def signup(body:Credentials,response:Response,database=Depends(db)):
    initialize(database)
    return register(database,body,response)

@app.post("/api/auth/login")
def signin(body:Credentials,response:Response,database=Depends(db)):
    initialize(database)
    return login(database,body,response)

@app.get("/api/auth/me")
def me(user=Depends(current_user)): return {"email":user["email"]}

@app.post("/api/auth/logout")
def signout(request:Request,response:Response,database=Depends(db)):
    return logout(request,response,database)

@app.post("/api/documents")
async def upload(file:UploadFile=File(...),mode:Literal["extractive","abstractive","cloud"]=Form("extractive"),cloud_consent:bool=Form(False),user=Depends(current_user),database=Depends(db)):
    try:
        data=await file.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES: raise HTTPException(413,"Maximum file size is 15 MB.")
        if mode=="cloud" and not cloud_consent: raise HTTPException(422,"Confirm permission to send selected excerpts to the AI provider.")
        paper=await run_in_threadpool(parse_pdf,data)
        if mode=="cloud": result=await run_in_threadpool(cloud_summary,paper["pages"])
        else: result=await run_in_threadpool(summarize,paper["pages"],mode)
        return await run_in_threadpool(save,database,user["_id"],{"title":paper["title"] or file.filename or "Untitled paper","doi_candidate":paper["doi_candidate"],"page_count":len(paper["pages"]),**result})
    except ValueError as e: raise HTTPException(422,str(e)) from e
    except httpx.HTTPStatusError as e: raise HTTPException(502,"AI provider rejected the request. Check model access, key and quota.") from e
    except httpx.RequestError as e: raise HTTPException(502,"AI provider unavailable. Try TextRank.") from e
    except (ImportError,OSError,RuntimeError,KeyError,IndexError) as e: raise HTTPException(503,"AI model unavailable or returned an invalid response. Try TextRank.") from e
    finally: await file.close()

@app.get("/api/documents")
def documents(user=Depends(current_user),database=Depends(db)): return library(database,user["_id"])

@app.delete("/api/documents/{id}")
def remove(id:str,user=Depends(current_user),database=Depends(db)):
    if not delete(database,user["_id"],id): raise HTTPException(404,"Document not found")
    return {"deleted":True}

class CitationRequest(BaseModel):
    doi:str=Field(min_length=1,max_length=300)
    style:Literal["APA","IEEE","MLA","Chicago"]="APA"

@app.post("/api/citations")
def citation(req:CitationRequest,user=Depends(current_user)):
    try:
        doi=req.doi.strip()
        for prefix in ("https://doi.org/","http://doi.org/"):
            if doi.lower().startswith(prefix): doi=doi[len(prefix):]
        metadata=lookup(doi)
        return {"metadata":metadata,"citation":format_citation(metadata,req.style),"warning":"Confirm the record matches your paper. Formatting is a basic draft, not full CSL compliance."}
    except ValueError as e: raise HTTPException(422,str(e)) from e
    except httpx.HTTPStatusError as e: raise HTTPException(404 if e.response.status_code==404 else 502,"Crossref lookup failed.") from e
    except httpx.RequestError as e: raise HTTPException(502,"Crossref unavailable. Try again.") from e
@app.get("/api/status")
def home():
    return {
        "message": "ResearchAI Backend Running Successfully",
        "status": "Online",
        "docs": "/docs"
    }