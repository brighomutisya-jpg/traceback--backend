from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from supabase import create_client
from dotenv import load_dotenv
import os

load_dotenv()

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://traceback-frontend.vercel.app"
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)



supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_KEY")
)

class DeviceIn(BaseModel):
    imei: str
    brand: str
    model: str
    color: str = ""
    owner_id: str = ""

class IncidentIn(BaseModel):
    imei: str
    type: str
    location: str = ""
    description: str = ""

@app.get("/")
def root():
    return {"status": "TraceBack API is running"}

@app.get("/debug")
def debug():
    return {
        "url": os.getenv("SUPABASE_URL"),
        "key_starts_with": os.getenv("SUPABASE_KEY", "")[:20]
    }

@app.get("/devices/{imei}")
def lookup_device(imei: str):
    result = supabase.table("devices").select("*").eq("imei", imei).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="IMEI not found in registry")
    return result.data[0]

@app.post("/devices")
def register_device(device: DeviceIn):
    existing = supabase.table("devices").select("imei").eq("imei", device.imei).execute()
    if existing.data:
        raise HTTPException(status_code=400, detail="This IMEI is already registered")
    data = {
        "imei": device.imei,
        "brand": device.brand,
        "model": device.model,
        "color": device.color,
    }
    if device.owner_id:
        data["owner_id"] = device.owner_id
    result = supabase.table("devices").insert(data).execute()
    return {"message": "Device registered successfully", "device": result.data[0]}

@app.post("/incidents")
def report_incident(incident: IncidentIn):
    device = supabase.table("devices").select("*").eq("imei", incident.imei).execute()
    if not device.data:
        raise HTTPException(status_code=404, detail="Device not found — register it first")
    device_id = device.data[0]["id"]
    supabase.table("incidents").insert({
        "imei": incident.imei,
        "type": incident.type,
        "location": incident.location,
        "description": incident.description,
        "device_id": device_id
    }).execute()
    supabase.table("devices").update({"status": incident.type}).eq("imei", incident.imei).execute()
    return {"message": f"Device reported as {incident.type}. IMEI flagged in registry."}


@app.get("/users/{owner_id}/devices")
def get_user_devices(owner_id: str):
    result = supabase.table("devices").select("*").eq("owner_id", owner_id).execute()
    return result.data

@app.get("/devices/{imei}/incidents")
def get_device_incidents(imei: str):
    result = supabase.table("incidents").select("*").eq("imei", imei).order("reported_at", desc=True).execute()
    return result.data

@app.get("/registry")
def get_all_devices():
    result = supabase.table("devices").select("*").order("registered_at", desc=True).execute()
    return result.data

@app.get("/incidents")
def get_all_incidents():
    result = supabase.table("incidents").select("*").order("reported_at", desc=True).execute()
    return result.data

class CheckLogIn(BaseModel):
    imei: str
    result: str
    shop_name: str = "Demo Repair Shop"

@app.post("/checks")
def log_check(check: CheckLogIn):
    supabase.table("checks").insert(check.dict()).execute()
    return {"message": "Check logged"}

@app.get("/checks")
def get_checks():
    result = supabase.table("checks").select("*").order("checked_at", desc=True).execute()
    return result.data