from __future__ import annotations
import os, sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional
import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parent.parent
DB_PATH=Path(os.getenv("SMARTSUPPORT_DB",ROOT/"smartsupport.db"))
STATUSES={"Open","In Progress","Resolved"}
PRIORITIES={"Low","Medium","High","Urgent"}
app=FastAPI(title="SmartSupport API",version="1.0.0",description="Customer support ticket management API.")
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def connect():
    db=sqlite3.connect(DB_PATH); db.row_factory=sqlite3.Row; db.execute("PRAGMA foreign_keys=ON"); return db
def init_db():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    with closing(connect()) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT,customer TEXT NOT NULL,email TEXT NOT NULL,subject TEXT NOT NULL,category TEXT NOT NULL DEFAULT 'General',priority TEXT NOT NULL DEFAULT 'Medium',status TEXT NOT NULL DEFAULT 'Open',description TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT,ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,sender TEXT NOT NULL,body TEXT NOT NULL,created_at TEXT NOT NULL);
        """)
        if db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]==0:
            stamp=now()
            samples=[
            ("Olivia Martin","olivia@example.com","Order hasn't arrived","Shipping","High","Open","My order was expected two days ago, but tracking has not updated."),
            ("Noah Williams","noah@example.com","Unable to reset password","Account","Urgent","In Progress","The password reset link keeps showing an expired message."),
            ("Ava Johnson","ava@example.com","Question about refund","Billing","Medium","Resolved","Could you explain when my refund will appear?"),
            ("Liam Brown","liam@example.com","Product arrived damaged","Returns","High","Open","The package arrived with a damaged item inside.")]
            db.executemany("INSERT INTO tickets(customer,email,subject,category,priority,status,description,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",[(*x,stamp,stamp) for x in samples]); db.commit()
@app.on_event("startup")
def startup(): init_db()
class TicketCreate(BaseModel):
    customer:str=Field(min_length=2,max_length=100); email:str=Field(min_length=5,max_length=160)
    subject:str=Field(min_length=3,max_length=180); category:str=Field(default="General",max_length=60)
    priority:Literal["Low","Medium","High","Urgent"]="Medium"; description:str=Field(min_length=5,max_length=5000)
class TicketUpdate(BaseModel):
    status:Optional[Literal["Open","In Progress","Resolved"]]=None
    priority:Optional[Literal["Low","Medium","High","Urgent"]]=None
    category:Optional[str]=Field(default=None,max_length=60)
class MessageCreate(BaseModel):
    sender:str=Field(default="Support Agent",min_length=2,max_length=100); body:str=Field(min_length=1,max_length=5000)
class DraftRequest(BaseModel):
    subject:str; description:str; customer:str="Customer"
def as_dict(row): return dict(row)
@app.get("/api/health")
def health(): return {"status":"ok","service":"SmartSupport"}
@app.get("/api/stats")
def stats():
    with closing(connect()) as db:
        total=db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        grouped={r["status"]:r["n"] for r in db.execute("SELECT status,COUNT(*) n FROM tickets GROUP BY status")}
        urgent=db.execute("SELECT COUNT(*) FROM tickets WHERE priority='Urgent' AND status!='Resolved'").fetchone()[0]
    return {"total":total,"open":grouped.get("Open",0),"in_progress":grouped.get("In Progress",0),"resolved":grouped.get("Resolved",0),"urgent":urgent}
@app.get("/api/tickets")
def list_tickets(search:str=Query("",max_length=160),status:str="All",priority:str="All"):
    sql="SELECT * FROM tickets WHERE 1=1"; args=[]
    if search.strip():
        term="%"+search.strip()+"%"; sql+=" AND (customer LIKE ? OR email LIKE ? OR subject LIKE ? OR description LIKE ?)"; args += [term]*4
    if status in STATUSES: sql+=" AND status=?"; args.append(status)
    if priority in PRIORITIES: sql+=" AND priority=?"; args.append(priority)
    sql+=" ORDER BY CASE priority WHEN 'Urgent' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END,updated_at DESC"
    with closing(connect()) as db: return [as_dict(r) for r in db.execute(sql,args).fetchall()]
@app.post("/api/tickets",status_code=201)
def create_ticket(p:TicketCreate):
    stamp=now()
    with closing(connect()) as db:
        cur=db.execute("INSERT INTO tickets(customer,email,subject,category,priority,status,description,created_at,updated_at) VALUES(?,?,?,?,?,'Open',?,?,?)",(p.customer,p.email,p.subject,p.category,p.priority,p.description,stamp,stamp))
        db.commit(); row=db.execute("SELECT * FROM tickets WHERE id=?",(cur.lastrowid,)).fetchone()
    return as_dict(row)
@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id:int):
    with closing(connect()) as db:
        row=db.execute("SELECT * FROM tickets WHERE id=?",(ticket_id,)).fetchone()
        if row is None: raise HTTPException(404,"Ticket not found")
        messages=db.execute("SELECT * FROM messages WHERE ticket_id=? ORDER BY created_at",(ticket_id,)).fetchall()
    result=as_dict(row); result["messages"]=[as_dict(m) for m in messages]; return result
@app.patch("/api/tickets/{ticket_id}")
def update_ticket(ticket_id:int,p:TicketUpdate):
    changes=p.model_dump(exclude_none=True)
    if not changes: raise HTTPException(400,"No changes supplied")
    changes["updated_at"]=now(); assignments=", ".join(k+"=?" for k in changes)
    with closing(connect()) as db:
        cur=db.execute("UPDATE tickets SET "+assignments+" WHERE id=? ",[*changes.values(),ticket_id])
        if not cur.rowcount: raise HTTPException(404,"Ticket not found")
        db.commit(); row=db.execute("SELECT * FROM tickets WHERE id=?",(ticket_id,)).fetchone()
    return as_dict(row)
@app.post("/api/tickets/{ticket_id}/messages",status_code=201)
def add_message(ticket_id:int,p:MessageCreate):
    with closing(connect()) as db:
        if db.execute("SELECT id FROM tickets WHERE id=?",(ticket_id,)).fetchone() is None: raise HTTPException(404,"Ticket not found")
        cur=db.execute("INSERT INTO messages(ticket_id,sender,body,created_at) VALUES(?,?,?,?)",(ticket_id,p.sender,p.body,now()))
        db.execute("UPDATE tickets SET updated_at=? WHERE id=?",(now(),ticket_id)); db.commit()
        row=db.execute("SELECT * FROM messages WHERE id=?",(cur.lastrowid,)).fetchone()
    return as_dict(row)
@app.post("/api/ai/draft")
async def draft_reply(p:DraftRequest):
    key=os.getenv("OPENAI_API_KEY"); base=os.getenv("OPENAI_BASE_URL","https://api.openai.com/v1").rstrip("/")
    if key:
        try:
            async with httpx.AsyncClient(timeout=25) as client:
                r=await client.post(base+"/chat/completions",headers={"Authorization":"Bearer "+key},json={"model":os.getenv("OPENAI_MODEL","gpt-4o-mini"),"messages":[{"role":"system","content":"Write a concise, empathetic professional support reply. Do not promise refunds or timelines."},{"role":"user","content":f"Customer: {p.customer}\nSubject: {p.subject}\nIssue: {p.description}"}],"temperature":0.5})
                r.raise_for_status(); return {"draft":r.json()["choices"][0]["message"]["content"].strip(),"source":"AI"}
        except (httpx.HTTPError,KeyError,IndexError,ValueError): pass
    return {"draft":f"Hi {p.customer},\n\nThank you for contacting us about \"{p.subject}\". I’m sorry for the inconvenience. We’re looking into this and would appreciate any additional details that could help us resolve it. We’ll keep you updated.\n\nBest regards,\nSupport Team","source":"local fallback"}
app.mount("/",StaticFiles(directory=ROOT/"static",html=True),name="static")
