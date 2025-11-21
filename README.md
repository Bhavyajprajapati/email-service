# ThinkRaft Email Service

Microservice for handling email operations via SMTP. Designed to run on Render and be called from Hugging Face Spaces.

## Features

- ✉️ Send OTP emails (verification & password reset)
- 🎉 Send welcome emails
- 📊 Send result emails with attachments
- 🔐 API key authentication
- 📝 Comprehensive logging
- 🚀 Easy deployment on Render

## Quick Start

### 1. Deploy on Render

**Option A: Using Blueprint (render.yaml)**
1. Fork this repository
2. Go to [Render Dashboard](https://dashboard.render.com)
3. Click "New +" → "Blueprint"
4. Connect your repository
5. Render will auto-detect `render.yaml` and deploy

**Option B: Manual Setup**
1. Go to [Render Dashboard](https://dashboard.render.com)
2. Click "New +" → "Web Service"
3. Connect repository
4. Configure:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port 8000`

### 2. Configure Environment Variables

In Render Dashboard → Environment: