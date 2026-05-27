# Secure Biometric Voting Engine

An AI-driven native desktop voting application built entirely in **100% Pure Python** to eliminate web-browser security vulnerabilities.

## 🚀 Key Features
- **Biometric Identity Binding:** Uses Dlib and OpenCV to extract 128-dimensional spatial vectors for real-time facial verification.
- **Advanced Cryptography:** Protects text credentials using salted Bcrypt adaptive hashing routines and signs active sessions via short-lived JSON Web Tokens (JWT).
- **Anti-Double Voting Logic:** Uses atomic database schema constraint flags to make ballot manipulation structurally impossible.
- **Isolated Client Environment:** Compiles natively outside the web browser via NiceGUI and PyWebView execution hooks.

## ⚙️ Project Structure
- `app/main.py` - Core layout engine, routing, and UI views.
- `app/face_processor.py` - Biometric vector calculations and face recognition processing.
- `app/database.py` - Database session factory and connections.
- `app/models.py` - Database table definitions and schema.
