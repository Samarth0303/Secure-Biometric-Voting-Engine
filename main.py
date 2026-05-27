import os
import base64
from datetime import datetime, timedelta
from typing import Optional

import cv2
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from passlib.context import CryptContext
import jwt
from jwt.exceptions import InvalidTokenError
from nicegui import app as ui_app, ui

from . import models, database, face_processor
from .database import get_db

# --- Cryptography & Configuration ---
SECRET_KEY = "super_secret_production_key_change_this"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
#CHUNK 1
ELECTION_PARTIES = [
    "Bharatiya Janata Party (BJP)",
    "Indian National Congress (INC)",
    "Aam Aadmi Party (AAP)",
    "All India Muslim Party (AIMP)",
    "Trinamool Congress (TNC)"
]

# --- Initialize FastAPI Application ---
app = FastAPI()

# Ensure DB tables exist
models.Base.metadata.create_all(bind=database.engine)

# --- Global Native Camera Handler & Streaming Route ---
GLOBAL_CAP = None

def gen_frames():
    global GLOBAL_CAP
    if GLOBAL_CAP is None or not GLOBAL_CAP.isOpened():
        GLOBAL_CAP = cv2.VideoCapture(0)
    
    while True:
        success, frame = GLOBAL_CAP.read()
        if not success:
            break
        else:
            ret, buffer = cv2.imencode('.jpg', frame)
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

# CRITICAL FIX: Declared BEFORE ui.run_with so FastAPI registers it cleanly
@app.get('/video_feed')
def video_feed():
    return StreamingResponse(gen_frames(), media_type='multipart/x-mixed-replace; boundary=frame')


# --- Core Security Helper Functions ---
def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user_from_cookie() -> Optional[models.User]:
    token = ui_app.storage.user.get('access_token')
    if not token:
        return None
    try:
        token = token.replace("Bearer ", "")
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        voter_id: str = payload.get("sub")
        if not voter_id:
            return None
        db = database.SessionLocal()
        user = db.query(models.User).filter(models.User.voter_id == voter_id).first()
        db.close()
        return user
    except InvalidTokenError:
        return None
#CHUNK 2
# --- Custom Pure Python Native Server-Side Webcam Component ---
class PythonWebcam(ui.element):
    def __init__(self) -> None:
        super().__init__('div')
        with self:
            self.image_box = ui.image('/video_feed').classes('w-80 h-60 border bg-dark rounded')
        
    async def get_frame_bytes(self) -> Optional[bytes]:
        global GLOBAL_CAP
        if GLOBAL_CAP and GLOBAL_CAP.isOpened():
            success, frame = GLOBAL_CAP.read()
            if success:
                _, buffer = cv2.imencode('.jpg', frame)
                return buffer.tobytes()
        return None
#CHUNK 3
# --- Python Shared Navbar Component ---
def create_navbar(current_user: Optional[models.User]) -> None:
    with ui.header().classes('bg-slate-800 text-white p-4 flex justify-between items-center w-full shadow-md'):
        ui.label('Secure Vote').classes('text-xl font-bold cursor-pointer').on('click', lambda: ui.navigate.to('/'))
        with ui.row().classes('items-center gap-4'):
            if current_user:
                ui.label(f'Welcome, {current_user.name}').classes('text-sm font-semibold text-emerald-400')
                ui.button('Logout', on_click=handle_logout).props('flat color=white')
            else:
                ui.button('Login', on_click=lambda: ui.navigate.to('/login')).props('flat color=white')
                ui.button('Register', on_click=lambda: ui.navigate.to('/register')).props('flat color=white')

def handle_logout() -> None:
    # 1. Clear out the token from the encrypted storage session completely
    ui_app.storage.user.clear()
    
    # 2. Push a confirmation notice to the screen
    ui.notify('Logged out successfully', type='positive')
    
    # 3. Force an immediate redirect back to the home page view
    ui.navigate.to('/')

# --- Pure Python Page Declarations ---

@ui.page('/')
def index_page() -> None:
    user = get_current_user_from_cookie()
    create_navbar(user)
   #CHUNK 4 
    with ui.column().classes('w-full max-w-2xl mx-auto mt-10 p-4 items-center justify-center text-center'):
        if not user:
            ui.label('SecureVote - Secure Biometric Voting').classes('text-4xl font-extrabold text-slate-800 mb-2')
            ui.label('Register your biometrics or log in to participate securely in the upcoming election.').classes('text-lg text-slate-500 mb-6')
            with     ui.row().classes('gap-4'):
                ui.button('Go to Login', on_click=lambda: ui.navigate.to('/login')).props('size=lg').classes('bg-blue-600 text-white')
                ui.button('Go to Register', on_click=lambda: ui.navigate.to('/register')).props('size=lg outline').classes('text-slate-600')
        else:
            with ui.card().classes('w-full p-6 shadow-lg border border-slate-100 rounded-xl'):
                ui.label('Voting Dashboard').classes('text-3xl font-bold text-center text-slate-800 mb-4')
                
                db = database.SessionLocal()
                vote_counts = db.query(models.User.voted_party, func.count(models.User.id)).filter(models.User.has_voted == True).group_by(models.User.voted_party).all()
                results = {party: count for party, count in vote_counts if party}
                db.close()

                if user.has_voted:
                    ui.notification(f'Your secure vote for {user.voted_party} has been recorded.', type='positive').classes('w-full mb-4')
                    ui.label('Live Election Results').classes('text-xl font-bold text-slate-700 mt-4 mb-2 text-left w-full border-b pb-2')
                    #CHUNK 5
                    with ui.column().classes('w-full gap-2 mt-2'):
                        for party in ELECTION_PARTIES:
                            count = results.get(party, 0)
                            with ui.row().classes('w-full justify-between items-center bg-slate-50 p-3 rounded-lg border'):
                                ui.label(party).classes('font-medium text-slate-700')
                                ui.badge(f'{count} Votes', color='blue').classes('p-2 text-sm')
                else:
                    ui.label('Please select a party below to cast your ballot.').classes('text-base text-amber-600 bg-amber-50 p-3 rounded-lg w-full text-center mb-4 border border-amber-200')
                    
                    selected_party = ui.radio(ELECTION_PARTIES).classes('text-lg gap-4 p-2 w-full')
                    
                    async def process_vote():
                        if not selected_party.value:
                            ui.notify('Please choose a political party before submitting.', type='warning')
                            return
                        
                        db_session = database.SessionLocal()
                        fresh_user = db_session.query(models.User).filter(models.User.id == user.id).first()
                        if fresh_user.has_voted:
                            ui.notify('Security Error: System indicates a ballot has already been cast.', type='negative')
                            db_session.close()
                            ui.navigate.to('/')
                            return
                        
                        fresh_user.has_voted = True
                        fresh_user.voted_party = selected_party.value
                        db_session.commit()
                        db_session.close()
                        ui.notify('Ballot cast securely. Your selection has been finalized.', type='positive')
                        ui.navigate.to('/')

                    ui.button('Cast Secure Vote', on_click=process_vote).props('size=lg').classes('bg-emerald-600 text-white w-full font-bold mt-4')

@ui.page('/register')
def register_page() -> None:
    if get_current_user_from_cookie():
        ui.navigate.to('/')
        return
    create_navbar(None)
    #CHUNK 6
    with ui.card().classes('w-full max-w-md mx-auto mt-10 p-6 shadow-xl rounded-xl border'):
        ui.label('Register Account').classes('text-2xl font-bold text-slate-800 mb-4')
        
        name_input = ui.input('Full Name').classes('w-full mb-2')
        email_input = ui.input('Email Address').classes('w-full mb-2')
        voter_input = ui.input('Voter ID String').classes('w-full mb-2')
        pass_input = ui.input('Password').props('type=password').classes('w-full mb-4')
        
        ui.label('Biometric Hardware Initialization').classes('text-sm font-semibold text-slate-600 mb-2')
        camera = PythonWebcam()
        
        has_snapshot = [False]
        captured_bytes = [b'']
        status_msg = ui.label('📷 Awaiting valid biometric matrix frame capture...').classes('text-sm text-amber-600 font-medium mt-2')

        async def take_snapshot():
            frame = await camera.get_frame_bytes()
            if frame:
                captured_bytes[0] = frame
                has_snapshot[0] = True
                status_msg.set_text('✓ Biometric snapshot frozen successfully!')
                status_msg.classes(replace='text-sm text-emerald-600 font-bold mt-2')
                ui.notify('Biometric checkpoint frame buffered.', type='positive')

        ui.button('Capture System Snapshot', on_click=take_snapshot).classes('bg-slate-700 text-white w-full mt-2')

        async def handle_registration():
            if not all([name_input.value, email_input.value, voter_input.value, pass_input.value]):
                ui.notify('All standard text form data values must be defined.', type='warning')
                return
            if not has_snapshot[0]:
                ui.notify('Biometric frame capture mandatory to extract identification points.', type='warning')
                return
            
            db = database.SessionLocal()
            if db.query(models.User).filter(models.User.voter_id == voter_input.value).first():
                ui.notify('Registration Rejected: Designated Voter ID already exists.', type='negative')
                db.close()
                return
            
            encoding = face_processor.get_face_encoding_from_bytes(captured_bytes[0])
            if not encoding:
                ui.notify('Biometric Extraction Exception: Target face unclear. Readjust lighting.', type='negative')
                db.close()
                return

            new_voter = models.User(
                name=name_input.value,
                email=email_input.value,
                voter_id=voter_input.value,
                password_hash=get_password_hash(pass_input.value),
                face_encoding=encoding,
                has_voted=False
            )
            db.add(new_voter)
            db.commit()
            db.close()
            ui.notify('Registration criteria metadata stored safely.', type='positive')
            ui.navigate.to('/login')

        ui.button('Complete Enrolment', on_click=handle_registration).classes('bg-blue-600 text-white w-full font-bold mt-6')

@ui.page('/login')
def login_page() -> None:
    if get_current_user_from_cookie():
        ui.navigate.to('/')
        return
    create_navbar(None)
    #CHUNK 7
    with ui.card().classes('w-full max-w-md mx-auto mt-10 p-6 shadow-xl rounded-xl border'):
        ui.label('Identity Verification Portal').classes('text-2xl font-bold text-slate-800 mb-4')
        
        voter_input = ui.input('Voter ID String').classes('w-full mb-2')
        pass_input = ui.input('Password Verification').props('type=password').classes('w-full mb-4')
        
        ui.label('Live Biometric Comparison Scan').classes('text-sm font-semibold text-slate-600 mb-2')
        camera = PythonWebcam()
        
        has_snapshot = [False]
        captured_bytes = [b'']
        status_msg = ui.label('📷 Scanner state: Awaiting facial verification scan...').classes('text-sm text-amber-600 font-medium mt-2')

        async def take_snapshot():
            frame = await camera.get_frame_bytes()
            if frame:
                captured_bytes[0] = frame
                has_snapshot[0] = True
                status_msg.set_text('✓ Scanner state: Live frame verification token locked!')
                status_msg.classes(replace='text-sm text-emerald-600 font-bold mt-2')
                ui.notify('Verification checkpoint frame buffered.', type='positive')

        ui.button('Capture Verification Frame', on_click=take_snapshot).classes('bg-slate-700 text-white w-full mt-2')

        async def handle_login():
            if not voter_input.value or not pass_input.value:
                ui.notify('Credentials required.', type='warning')
                return
            if not has_snapshot[0]:
                ui.notify('Live biometric snapshot required for comparison pass.', type='warning')
                return
            
            db = database.SessionLocal()
            user = db.query(models.User).filter(models.User.voter_id == voter_input.value).first()
            if not user or not verify_password(pass_input.value, user.password_hash):
                ui.notify('Authentication Failure: Invalid credentials.', type='negative')
                db.close()
                return
            
            is_matched = face_processor.compare_encodings(user.face_encoding, captured_bytes[0])
            if not is_matched:
                ui.notify('Biometric Match Exception: Identity check failed.', type='negative')
                db.close()
                return
                
            token = create_access_token(data={"sub": user.voter_id})
            ui_app.storage.user['access_token'] = f"Bearer {token}"
            db.close()
            ui.notify('Biometric match approved. Dashboard unlocked.', type='positive')
            ui.navigate.to('/')

        ui.button('Verify Matrix Identity & Login', on_click=handle_login).classes('bg-emerald-600 text-white w-full font-bold mt-6')

# --- Initialization Hook for FastAPI Integration ---
# --- Standalone Desktop Window Initialization Hook ---
# We remove 'app=app' to stop the argument collision. Instead, we use NiceGUI's 
# native app instance (ui_app) to explicitly mount our custom FastAPI 'app' configurations.
ui_app.mount('/', app)

ui.run(
    storage_secret="change_this_to_another_long_random_string_for_production_sessions",
    title="Biometric Voting Engine",
    native=True
)