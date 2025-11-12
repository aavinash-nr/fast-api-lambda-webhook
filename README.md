# Simple Webhook Receiver

A lightweight, unlimited webhook receiver built with FastAPI for internal use. Inspired by webhook.site but without limitations.

## ✨ Features

- ✅ **Unlimited requests** - No 100 request limit
- ✅ **No authentication** - Perfect for internal/testing use
- ✅ **Real-time UI** - Auto-refreshes every 2 seconds
- ✅ **All HTTP methods** - GET, POST, PUT, DELETE, PATCH, etc.
- ✅ **DynamoDB storage** - Persistent storage with auto-cleanup (30 days)
- ✅ **IST timezone** - All timestamps in Indian Standard Time
- ✅ **Dark mode UI** - Clean, webhook.site-inspired interface
- ✅ **JSON syntax highlighting** - Pretty-printed with copy buttons

## 🚀 Quick Start

### Local Development

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run locally**
   ```bash
   python main.py
   ```

3. **Open in browser**
   ```
   http://localhost:8000
   ```

### Deploy to AWS Lambda

1. **Build**
   ```bash
   sam build
   ```

2. **Deploy**
   ```bash
   sam deploy --guided
   ```

3. **Get your URL**
   - After deployment, SAM will output your API Gateway URL
   - Open it in your browser to start receiving webhooks!

## 📁 Project Structure

```
.
├── main.py              # FastAPI application with Mangum adapter
├── requirements.txt     # Python dependencies
├── template.yaml        # AWS SAM configuration
├── send_test.py        # Test script to send sample requests
└── README.md           # This file
```

## 🧪 Testing

Use the included test script to send sample requests:

```bash
# Local testing (default)
python send_test.py YOUR-WEBHOOK-ID

# Testing deployed Lambda
python send_test.py YOUR-WEBHOOK-ID https://your-api-url.execute-api.region.amazonaws.com
```

The script sends 6 different types of requests:
- POST with JSON payload
- POST with form data
- GET with query parameters
- PUT request
- DELETE request
- Simulated Stripe webhook

**Examples:**
```bash
# Test locally
python send_test.py abc123

# Test on AWS Lambda
python send_test.py abc123 https://abc123xyz.execute-api.us-east-1.amazonaws.com
```

## 🔧 Configuration

### Environment Variables

- `USE_DYNAMODB` - Set to `"true"` for DynamoDB storage (default in Lambda)
- `DYNAMODB_TABLE_NAME` - DynamoDB table name (default: `WebhookRequests`)

### Storage Modes

**Local (In-Memory):**
- Uses Python dictionary
- Fast but temporary
- Perfect for development

**Lambda (DynamoDB):**
- Persistent storage
- Auto-deletes after 30 days (TTL)
- Scales automatically

## 📊 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Main UI |
| `/webhook/{id}` | ANY | Receive webhooks |
| `/api/webhook/{id}/requests` | GET | Get all requests |
| `/api/webhook/{id}/request/{req_id}` | DELETE | Delete single request |
| `/api/webhook/{id}/clear` | DELETE | Clear all requests |
| `/health` | GET | Health check |

## 💡 How It Works

1. **Mangum Adapter** - Converts AWS Lambda events to ASGI format for FastAPI
2. **No Docker Required** - Pure Python deployment with SAM
3. **Automatic Packaging** - SAM handles all dependencies automatically
4. **DynamoDB Integration** - Seamless persistent storage in Lambda

## 🛠️ Tech Stack

- **Framework:** FastAPI 0.104.1
- **Server:** Uvicorn 0.24.0
- **Lambda Adapter:** Mangum 0.17.0
- **Database:** DynamoDB (AWS) / In-Memory (Local)
- **Deployment:** AWS SAM
- **Runtime:** Python 3.13

## 📝 Notes

- Requests auto-delete after 30 days in DynamoDB
- UI auto-refreshes every 2 seconds
- All timestamps displayed in IST (UTC+5:30)
- Each webhook URL is a unique UUID
