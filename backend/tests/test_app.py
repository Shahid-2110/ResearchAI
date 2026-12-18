import fitz, mongomock, pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import db
from app.services import cloud_ai
from app import main
import httpx

HEAD={"X-ResearchAI":"1"}
PASSWORD="test-password-12345"

@pytest.fixture
def database():
    database=mongomock.MongoClient(tz_aware=True).researchai
    app.dependency_overrides[db]=lambda:database
    yield database
    app.dependency_overrides.clear()

def signup(c,email="first@example.com"):
    return c.post("/api/auth/register",json={"email":email,"password":PASSWORD},headers=HEAD)

def pdf():
    with fitz.open() as d:
        p=d.new_page()
        p.insert_text((50,50),"This research investigates scientific document summarization using\n statistical methods and evaluates the resulting summaries.\n The results indicate that the method requires further evaluation.")
        return d.tobytes()

def test_auth(database):
    c=TestClient(app)
    assert c.get("/api/documents").status_code==401
    r=signup(c)
    assert r.status_code==201,r.text
    assert "HttpOnly" in r.headers["set-cookie"]
    assert database.users.find_one()["password_hash"]!=PASSWORD
    assert c.get("/api/auth/me").json()=={"email":"first@example.com"}
    assert signup(c).status_code==409
    assert c.post("/api/auth/logout",headers=HEAD).status_code==200
    assert c.get("/api/auth/me").status_code==401
    assert c.post("/api/auth/login",headers=HEAD,json={"email":"first@example.com","password":"wrong-password-123"}).status_code==401
    assert c.post("/api/auth/login",headers=HEAD,json={"email":"first@example.com","password":PASSWORD}).status_code==200

def test_request_header(database):
    assert TestClient(app).post("/api/auth/register",json={"email":"a@b.com","password":PASSWORD}).status_code==403

def test_document_isolation(database):
    a,b=TestClient(app),TestClient(app)
    assert signup(a).status_code==201
    assert signup(b,"second@example.com").status_code==201
    assert a.post("/api/documents",headers=HEAD,files={"file":("bad.pdf",b"bad")}).status_code==422
    r=a.post("/api/documents",headers=HEAD,files={"file":("paper.pdf",pdf())})
    assert r.status_code==200,r.text
    paper=r.json()
    assert paper["evidence"][0]["page"]==1
    assert a.get("/api/documents").json()[0]["id"]==paper["id"]
    assert b.get("/api/documents").json()==[]
    assert b.delete("/api/documents/"+paper["id"],headers=HEAD).status_code==404
    assert a.delete("/api/documents/"+paper["id"],headers=HEAD).status_code==200
    assert a.get("/api/documents").json()==[]

def test_citation(database,monkeypatch):
    c=TestClient(app);signup(c)
    assert c.post("/api/citations",headers=HEAD,json={"doi":"invalid"}).status_code==422
    monkeypatch.setattr(main,"lookup",lambda doi:{"doi":doi,"title":"Test study","authors":[{"given":"A","family":"Researcher"}],"year":2024,"venue":"Test journal","volume":"2","issue":"","pages":"1-2"})
    r=c.post("/api/citations",headers=HEAD,json={"doi":"https://doi.org/10.1234/example","style":"IEEE"})
    assert r.status_code==200
    assert "Test study" in r.json()["citation"]

def test_cloud_consent_and_provider(database,monkeypatch):
    c=TestClient(app);signup(c)
    assert c.post("/api/documents",headers=HEAD,files={"file":("paper.pdf",pdf())},data={"mode":"cloud"}).status_code==422
    monkeypatch.setattr(cloud_ai,"OPENAI_API_KEY","")
    r=c.post("/api/documents",headers=HEAD,files={"file":("paper.pdf",pdf())},data={"mode":"cloud","cloud_consent":"true"})
    assert r.status_code==422
    monkeypatch.setattr(cloud_ai,"OPENAI_API_KEY","fake-test-key")
    def fake_post(url,**kwargs):
        assert url=="https://api.openai.com/v1/chat/completions"
        assert kwargs["headers"]["Authorization"]=="Bearer fake-test-key"
        return httpx.Response(200,json={"choices":[{"message":{"content":"Test summary"}}]},request=httpx.Request("POST",url))
    monkeypatch.setattr(cloud_ai.httpx,"post",fake_post)
    r=c.post("/api/documents",headers=HEAD,files={"file":("paper.pdf",pdf())},data={"mode":"cloud","cloud_consent":"true"})
    assert r.status_code==200,r.text
    assert r.json()["summary"]=="Test summary"
    assert "fake-test-key" not in r.text
