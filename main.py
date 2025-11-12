"""
Simple Webhook Receiver - FastAPI Application
Captures and displays webhook requests in real-time
Supports both in-memory and DynamoDB storage
"""
import uuid
import json
import os
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from collections import OrderedDict
from decimal import Decimal

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

# IST Timezone (UTC+5:30)
IST = timezone(timedelta(hours=5, minutes=30))

app = FastAPI(title="Simple Webhook Receiver")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Storage configuration
USE_DYNAMODB = os.environ.get("USE_DYNAMODB", "false").lower() == "true"
DYNAMODB_TABLE_NAME = os.environ.get("DYNAMODB_TABLE_NAME", "WebhookRequests")

# DynamoDB setup
if USE_DYNAMODB:
    try:
        import boto3
        from boto3.dynamodb.conditions import Key
        
        dynamodb = boto3.resource('dynamodb')
        table = dynamodb.Table(DYNAMODB_TABLE_NAME)
        print(f"✅ Using DynamoDB table: {DYNAMODB_TABLE_NAME}")
    except Exception as e:
        print(f"⚠️  DynamoDB initialization failed: {e}")
        print("Falling back to in-memory storage")
        USE_DYNAMODB = False

# In-memory storage (fallback or local development)
webhooks: Dict[str, OrderedDict] = {}  # {webhook_id: OrderedDict of requests}

def convert_decimals(obj):
    """Convert DynamoDB Decimal types to int/float for JSON serialization"""
    if isinstance(obj, list):
        return [convert_decimals(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: convert_decimals(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    else:
        return obj

def get_webhook_requests_memory(webhook_id: str) -> OrderedDict:
    """Get or create webhook request storage (in-memory)"""
    if webhook_id not in webhooks:
        webhooks[webhook_id] = OrderedDict()
    return webhooks[webhook_id]

def get_webhook_requests_dynamodb(webhook_id: str) -> dict:
    """Get all requests for a webhook from DynamoDB"""
    try:
        response = table.query(
            KeyConditionExpression=Key('webhook_id').eq(webhook_id),
            ScanIndexForward=False  # Sort by timestamp descending
        )
        
        requests = {}
        for item in response['Items']:
            request_id = item['request_id']
            # Remove DynamoDB keys from the data
            item_data = {k: v for k, v in item.items() if k not in ['webhook_id', 'request_id', 'ttl']}
            requests[request_id] = convert_decimals(item_data)
        
        return requests
    except Exception as e:
        print(f"Error querying DynamoDB: {e}")
        return {}

def add_request_to_webhook_memory(webhook_id: str, request_data: dict):
    """Add a request to webhook storage - UNLIMITED (in-memory)"""
    requests = get_webhook_requests_memory(webhook_id)
    request_id = str(uuid.uuid4())[:8]
    requests[request_id] = request_data
    return request_id

def add_request_to_webhook_dynamodb(webhook_id: str, request_data: dict):
    """Add a request to webhook storage in DynamoDB"""
    try:
        request_id = str(uuid.uuid4())[:8]
        
        # Add TTL (30 days from now) - optional, remove if you want unlimited storage
        ttl = int((datetime.now(IST) + timedelta(days=30)).timestamp())
        
        item = {
            'webhook_id': webhook_id,
            'request_id': request_id,
            'ttl': ttl,  # DynamoDB will auto-delete after this time
            **request_data
        }
        
        table.put_item(Item=item)
        return request_id
    except Exception as e:
        print(f"Error writing to DynamoDB: {e}")
        # Fallback to in-memory
        return add_request_to_webhook_memory(webhook_id, request_data)

def delete_request_memory(webhook_id: str, request_id: str) -> bool:
    """Delete a specific request (in-memory)"""
    requests = get_webhook_requests_memory(webhook_id)
    if request_id in requests:
        del requests[request_id]
        return True
    return False

def delete_request_dynamodb(webhook_id: str, request_id: str) -> bool:
    """Delete a specific request from DynamoDB"""
    try:
        table.delete_item(
            Key={
                'webhook_id': webhook_id,
                'request_id': request_id
            }
        )
        return True
    except Exception as e:
        print(f"Error deleting from DynamoDB: {e}")
        return False

def clear_webhook_requests_memory(webhook_id: str):
    """Clear all requests for a webhook (in-memory)"""
    if webhook_id in webhooks:
        webhooks[webhook_id].clear()

def clear_webhook_requests_dynamodb(webhook_id: str):
    """Clear all requests for a webhook from DynamoDB"""
    try:
        # Query all items for this webhook
        response = table.query(
            KeyConditionExpression=Key('webhook_id').eq(webhook_id)
        )
        
        # Batch delete
        with table.batch_writer() as batch:
            for item in response['Items']:
                batch.delete_item(
                    Key={
                        'webhook_id': item['webhook_id'],
                        'request_id': item['request_id']
                    }
                )
    except Exception as e:
        print(f"Error clearing DynamoDB: {e}")

# Wrapper functions that choose storage backend
def get_webhook_requests(webhook_id: str):
    """Get requests using configured storage backend"""
    if USE_DYNAMODB:
        return get_webhook_requests_dynamodb(webhook_id)
    else:
        return dict(get_webhook_requests_memory(webhook_id))

def add_request_to_webhook(webhook_id: str, request_data: dict):
    """Add request using configured storage backend"""
    if USE_DYNAMODB:
        return add_request_to_webhook_dynamodb(webhook_id, request_data)
    else:
        return add_request_to_webhook_memory(webhook_id, request_data)

def delete_request(webhook_id: str, request_id: str) -> bool:
    """Delete request using configured storage backend"""
    if USE_DYNAMODB:
        return delete_request_dynamodb(webhook_id, request_id)
    else:
        return delete_request_memory(webhook_id, request_id)

def clear_webhook_requests(webhook_id: str):
    """Clear all requests using configured storage backend"""
    if USE_DYNAMODB:
        clear_webhook_requests_dynamodb(webhook_id)
    else:
        clear_webhook_requests_memory(webhook_id)

@app.get("/", response_class=HTMLResponse)
async def home():
    """Serve the main UI"""
    return """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Simple Webhook Receiver</title>
    <style>
        :root {
            --bg-dark: #1a1a1a;
            --bg-medium: #222;
            --bg-light: #2a2a2a;
            --border-color: #3a3a3a;
            --text-primary: #e0e0e0;
            --text-secondary: #999;
            --blue: #007bff;
            --green: #28a745;
            --red: #dc3545;
            --yellow: #ffc107;
            --cyan: #17a2b8;
        }
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: var(--bg-dark);
            min-height: 100vh;
            color: var(--text-primary);
        }
        .container {
            max-width: 100%;
            height: 100vh;
            background: var(--bg-dark);
            overflow: hidden;
            display: flex;
            flex-direction: column;
        }
        .header {
            background: var(--bg-light);
            color: white;
            padding: 20px 30px;
            border-bottom: 1px solid var(--border-color);
        }
        .header h1 {
            font-size: 1.5em;
            margin-bottom: 5px;
            font-weight: 500;
        }
        .header p {
            opacity: 0.7;
            font-size: 0.9em;
        }
        .webhook-section {
            padding: 20px 30px;
            background: var(--bg-light);
            border-bottom: 1px solid var(--border-color);
        }
        .webhook-url-box {
            display: flex;
            gap: 10px;
            margin-bottom: 10px;
        }
        .webhook-url {
            flex: 1;
            padding: 12px;
            font-size: 14px;
            border: 1px solid var(--border-color);
            border-radius: 4px;
            font-family: 'Courier New', monospace;
            background: var(--bg-dark);
            color: var(--text-primary);
        }
        .btn {
            padding: 10px 20px;
            border: none;
            border-radius: 4px;
            font-size: 14px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s;
        }
        .btn-small {
            padding: 5px 10px;
            font-size: 12px;
        }
        .btn-primary {
            background: var(--blue);
            color: white;
        }
        .btn-primary:hover {
            background: #0056b3;
        }
        .btn-success {
            background: var(--green);
            color: white;
        }
        .btn-success:hover {
            background: #218838;
        }
        .btn-danger {
            background: var(--red);
            color: white;
            padding: 8px 15px;
            font-size: 13px;
        }
        .btn-danger:hover {
            background: #c82333;
        }
        .main-content {
            display: flex;
            flex: 1;
            overflow: hidden;
        }
        .sidebar {
            width: 300px;
            background: var(--bg-medium);
            border-right: 1px solid var(--border-color);
            overflow-y: auto;
            flex-shrink: 0;
        }
        .sidebar-header {
            padding: 15px;
            background: var(--bg-light);
            font-weight: 500;
            font-size: 13px;
            border-bottom: 1px solid var(--border-color);
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        .request-item {
            padding: 12px 15px;
            border-bottom: 1px solid var(--bg-light);
            cursor: pointer;
            transition: background 0.15s;
            color: var(--text-primary);
        }
        .request-item:hover {
            background: var(--bg-light);
        }
        .request-item.active {
            background: var(--blue);
            color: white;
        }
        .request-method {
            display: inline-block;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
            margin-right: 8px;
        }
        .method-GET { background: var(--green); color: white; }
        .method-POST { background: var(--blue); color: white; }
        .method-PUT { background: var(--yellow); color: black; }
        .method-DELETE { background: var(--red); color: white; }
        .method-PATCH { background: var(--cyan); color: white; }
        .method-OPTIONS, .method-HEAD { background: #6c757d; color: white; }
        .content-area {
            flex: 1;
            padding: 20px 30px;
            overflow-y: auto;
            background: var(--bg-dark);
        }
        .empty-state {
            text-align: center;
            padding: 60px 20px;
            color: #666;
        }
        .empty-state-icon {
            font-size: 4em;
            margin-bottom: 20px;
            opacity: 0.3;
        }
        .waiting {
            text-align: center;
            padding: 40px;
            color: #666;
        }
        .spinner {
            border: 3px solid var(--border-color);
            border-top: 3px solid var(--blue);
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 20px auto;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .delete-btn-container {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        h2 {
            color: var(--text-primary);
            margin-bottom: 15px;
        }
        
        /* New Styles for Collapsible Sections */
        .details-section {
            border: 1px solid var(--border-color);
            border-radius: 4px;
            margin-bottom: 15px;
            background: var(--bg-medium);
        }
        .details-section summary {
            padding: 12px 15px;
            background: var(--bg-light);
            cursor: pointer;
            font-weight: 600;
            list-style: none;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .details-section summary::-webkit-details-marker {
            display: none;
        }
        .details-section summary::before {
            content: '►';
            font-size: 0.8em;
            margin-right: 10px;
            transition: transform 0.2s;
        }
        .details-section[open] summary::before {
            transform: rotate(90deg);
        }
        .details-content {
            padding: 15px;
            border-top: 1px solid var(--border-color);
        }
        .key-value-grid {
            display: grid;
            grid-template-columns: minmax(150px, 25%) 1fr;
            gap: 10px 15px;
            font-size: 13px;
        }
        .key-value-grid .key {
            font-weight: 600;
            color: var(--text-secondary);
            word-break: break-all;
        }
        .key-value-grid .value {
            font-family: 'Courier New', monospace;
            color: var(--text-primary);
            word-break: break-all;
        }
        .body-controls {
            display: flex;
            gap: 10px;
            padding: 10px;
            background: var(--bg-light);
            border-bottom: 1px solid var(--border-color);
            align-items: center;
        }
        .btn-toggle {
            background: var(--border-color);
            color: var(--text-primary);
        }
        .btn-toggle.active {
            background: var(--blue);
            color: white;
        }
        .btn-copy-body {
            margin-left: auto;
            background: #444;
            color: var(--text-primary);
        }
        .btn-copy-body.copied {
            background: var(--green);
        }
        pre {
            background: var(--bg-dark);
            padding: 10px;
            border-radius: 4px;
            overflow-x: auto;
            font-family: 'Courier New', monospace;
            font-size: 14px;
        }
        pre.pre-wrap {
            white-space: pre-wrap;
            word-break: break-all;
        }

        /* Syntax Highlighting */
        .json-key { color: #9cdcfe; }
        .json-string { color: #ce9178; }
        .json-number { color: #b5cea8; }
        .json-boolean { color: #569cd6; }
        .json-null { color: #569cd6; }

    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Simple Webhook Receiver</h1>
            <p>Capture and inspect HTTP requests</p>
        </div>
        
        <div class="webhook-section">
            <div class="webhook-url-box">
                <input type="text" class="webhook-url" id="webhookUrl" readonly>
                <button class="btn btn-success" onclick="copyUrl()">Copy</button>
                <button class="btn btn-primary" onclick="newWebhook()">New URL</button>
            </div>
            <button class="btn btn-danger" onclick="clearRequests()">Clear All Requests</button>
        </div>
        
        <div class="main-content">
            <div class="sidebar">
                <div class="sidebar-header">
                    Inbox (<span id="sidebarCount">0</span>)
                </div>
                <div id="requestList">
                    <div class="waiting">
                        <div class="spinner"></div>
                        <p>Waiting for requests...</p>
                    </div>
                </div>
            </div>
            
            <div class="content-area">
                <div class="empty-state" id="emptyState">
                    <div class="empty-state-icon">📭</div>
                    <h2>No Request Selected</h2>
                    <p>Send a request to your webhook URL to see it here</D>
                </div>
                <div id="requestDetail" style="display: none;"></div>
            </div>
        </div>
    </div>

    <script>
        let webhookId = localStorage.getItem('webhookId') || generateUUID();
        let requests = {};
        let currentRequestId = null;
        let pollInterval;

        function generateUUID() {
            return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
                const r = Math.random() * 16 | 0;
                const v = c === 'x' ? r : (r & 0x3 | 0x8);
                return v.toString(16);
            });
        }

        function init() {
            localStorage.setItem('webhookId', webhookId);
            updateWebhookUrl();
            startPolling();
        }

        function updateWebhookUrl() {
            const url = window.location.origin + '/webhook/' + webhookId;
            document.getElementById('webhookUrl').value = url;
        }

        function copyUrl() {
            const input = document.getElementById('webhookUrl');
            input.select();
            
            try {
                document.execCommand('copy');
                
                // Update button text
                const btn = event.target;
                const originalText = btn.textContent;
                btn.textContent = '✓ Copied!';
                btn.style.background = '#28a745';
                
                setTimeout(() => {
                    btn.textContent = originalText;
                    btn.style.background = '';
                }, 2000);
            } catch (err) {
                console.error('Failed to copy:', err);
                alert('Failed to copy URL. Please copy manually.');
            }
        }

        function newWebhook() {
            webhookId = generateUUID();
            localStorage.setItem('webhookId', webhookId);
            updateWebhookUrl();
            requests = {};
            currentRequestId = null;
            updateUI();
        }

        async function fetchRequests() {
            try {
                const response = await fetch('/api/webhook/' + webhookId + '/requests');
                if (response.ok) {
                    const data = await response.json();
                    
                    // Check if new data is different
                    if (JSON.stringify(requests) !== JSON.stringify(data.requests)) {
                        requests = data.requests;
                        updateUI();
                    }
                }
            } catch (error) {
                console.error('Error fetching requests:', error);
            }
        }

        function startPolling() {
            if (pollInterval) clearInterval(pollInterval);
            fetchRequests();
            pollInterval = setInterval(fetchRequests, 2000);
        }

        function updateUI() {
            const requestList = document.getElementById('requestList');
            const count = Object.keys(requests).length;
            
            document.getElementById('sidebarCount').textContent = count;

            if (count === 0) {
                requestList.innerHTML = '<div class="waiting"><p>Waiting for requests...</p></div>';
                showEmptyState();
                return;
            }

            let html = '';
            const sortedRequests = Object.entries(requests).sort((a, b) => {
                // Sort by timestamp descending
                return new Date(b[1].timestamp) - new Date(a[1].timestamp);
            });
            
            for (const [id, req] of sortedRequests) {
                const isActive = id === currentRequestId ? 'active' : '';
                const time = new Date(req.timestamp).toLocaleTimeString();
                html += `
                    <div class="request-item ${isActive}" onclick="showRequest('${id}')">
                        <div class="delete-btn-container">
                            <div>
                                <span class="request-method method-${req.method}">${req.method}</span>
                                <strong>#${id}</strong>
                            </div>
                            <button class="btn btn-danger btn-small" onclick="deleteRequest(event, '${id}')">×</button>
                        </div>
                        <div style="margin-top: 5px; font-size: 0.9em; opacity: 0.7;">
                            ${time} • ${req.ip}
                        </div>
                    </div>
                `;
            }
            
            requestList.innerHTML = html;

            if (currentRequestId && requests[currentRequestId]) {
                showRequest(currentRequestId, true); // true to avoid re-selecting
            } else if (!currentRequestId && count > 0) {
                showEmptyState();
            }
        }

        function showEmptyState() {
            document.getElementById('emptyState').style.display = 'block';
            document.getElementById('requestDetail').style.display = 'none';
        }

        function showRequest(id, isRefresh = false) {
            if (!isRefresh) {
                currentRequestId = id;
            }
            
            const req = requests[id];
            if (!req) {
                currentRequestId = null;
                showEmptyState();
                updateUI();
                return;
            }
            
            document.getElementById('emptyState').style.display = 'none';
            document.getElementById('requestDetail').style.display = 'block';
            
            const detail = document.getElementById('requestDetail');
            
            // --- Build Request Details & Headers Section ---
            let headersHtml = '<div class="key-value-grid">';
            headersHtml += `
                <div class="key">Method</div><div class="value">${req.method}</div>
                <div class="key">Path</div><div class="value">${escapeHtml(req.path || '/')}</div>
                <div class="key">Time</div><div class="value">${new Date(req.timestamp).toLocaleString()}</div>
                <div class="key">IP Address</div><div class="value">${req.ip || 'N/A'}</div>
            `;
            
            for (const [key, value] of Object.entries(req.headers)) {
                headersHtml += `<div class="key">${escapeHtml(key)}</div><div class="value">${escapeHtml(value)}</div>`;
            }
            headersHtml += '</div>';

            // --- Build Query Strings Section ---
            let queryHtml = '';
            if (req.query_params && Object.keys(req.query_params).length > 0) {
                let queryGrid = '<div class="key-value-grid">';
                for (const [key, value] of Object.entries(req.query_params)) {
                    queryGrid += `<div class="key">${escapeHtml(key)}</div><div class="value">${escapeHtml(value)}</div>`;
                }
                queryGrid += '</div>';
                
                queryHtml = `
                    <details class="details-section" open>
                        <summary>Query Strings</summary>
                        <div class="details-content">${queryGrid}</div>
                    </details>
                `;
            }
            
            // --- Build Request Content Section ---
            let bodyHtml = '';
            if (req.body !== null && req.body !== undefined) {
                const rawBody = (typeof req.body === 'string') ? req.body : JSON.stringify(req.body, null, 2);
                const isJson = isValidJSON(rawBody);
                
                const bodyContent = isJson ? syntaxHighlight(rawBody) : escapeHtml(rawBody);
                
                bodyHtml = `
                    <details class="details-section" open>
                        <summary>Request Content</summary>
                        <div class="body-controls">
                            <button id="btnFormatJson" class="btn btn-small btn-toggle ${isJson ? 'active' : ''}" onclick="toggleFormatJson(this)">Format JSON</button>
                            <button id="btnWordWrap" class="btn btn-small btn-toggle" onclick="toggleWordWrap(this)">Word Wrap</button>
                            <button class="btn btn-small btn-copy-body" onclick="copyBody(this)">Copy</button>
                        </div>
                        <div class="details-content">
                            <pre id="requestBodyPre" data-raw-body="${escapeHtml(rawBody)}">${bodyContent}</pre>
                        </div>
                    </details>
                `;
            }

            // --- Assemble Final HTML ---
            detail.innerHTML = `
                <h2>${escapeHtml(req.method)} ${escapeHtml(req.path || '/')}</h2>
                <details class="details-section" open>
                    <summary>Request Details & Headers</summary>
                    <div class="details-content">${headersHtml}</div>
                </details>
                ${queryHtml}
                ${bodyHtml}
            `;
            
            if (!isRefresh) {
                updateUI(); // Re-render sidebar to highlight active item
            }
        }
        
        function toggleFormatJson(btn) {
            const pre = document.getElementById('requestBodyPre');
            const rawBody = pre.dataset.rawBody;
            
            if (btn.classList.contains('active')) {
                // Unformat
                pre.innerHTML = escapeHtml(rawBody);
                btn.classList.remove('active');
            } else {
                // Format
                if (isValidJSON(rawBody)) {
                    pre.innerHTML = syntaxHighlight(JSON.stringify(JSON.parse(rawBody), null, 2));
                    btn.classList.add('active');
                } else {
                    // Not valid JSON, flash the button
                    btn.textContent = 'Not JSON';
                    setTimeout(() => btn.textContent = 'Format JSON', 1000);
                }
            }
        }
        
        function toggleWordWrap(btn) {
            const pre = document.getElementById('requestBodyPre');
            pre.classList.toggle('pre-wrap');
            btn.classList.toggle('active');
        }

        function copyBody(btn) {
            const pre = document.getElementById('requestBodyPre');
            const text = pre.textContent;
            
            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            
            try {
                document.execCommand('copy');
                const originalText = btn.innerHTML;
                btn.innerHTML = 'Copied!';
                btn.classList.add('copied');
                
                setTimeout(() => {
                    btn.innerHTML = originalText;
                    btn.classList.remove('copied');
                }, 1500);
            } catch (err) {
                console.error('Failed to copy:', err);
            }
            
            document.body.removeChild(textarea);
        }

        function isValidJSON(str) {
            if (typeof str !== 'string') return false;
            try {
                JSON.parse(str);
                return true;
            } catch (e) {
                return false;
            }
        }

        function escapeHtml(text) {
            if (typeof text !== 'string') text = String(text);
            const map = {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#039;'
            };
            return text.replace(/[&<>"']/g, function(m) { return map[m]; });
        }

        function syntaxHighlight(json) {
            if (typeof json !== 'string') {
                json = JSON.stringify(json, null, 2);
            }
            json = json.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
            return json.replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, function (match) {
                let cls = 'json-number';
                if (/^"/.test(match)) {
                    if (/:$/.test(match)) {
                        cls = 'json-key';
                    } else {
                        cls = 'json-string';
                    }
                } else if (/true|false/.test(match)) {
                    cls = 'json-boolean';
                } else if (/null/.test(match)) {
                    cls = 'json-null';
                }
                return '<span class="' + cls + '">' + match + '</span>';
            });
        }

        async function deleteRequest(event, id) {
            event.stopPropagation();
            
            try {
                const response = await fetch('/api/webhook/' + webhookId + '/request/' + id, {
                    method: 'DELETE'
                });
                if (response.ok) {
                    delete requests[id];
                    if (currentRequestId === id) {
                        currentRequestId = null;
                        showEmptyState();
                    }
                    updateUI(); // Re-render sidebar
                }
            } catch (error) {
                console.error('Error deleting request:', error);
            }
        }

        async function clearRequests() {
            if (confirm('Clear all requests for this webhook?')) {
                try {
                    const response = await fetch('/api/webhook/' + webhookId + '/clear', {
                        method: 'DELETE'
                    });
                    if (response.ok) {
                        requests = {};
                        currentRequestId = null;
                        updateUI();
                    }
                } catch (error) {
                    console.error('Error clearing requests:', error);
                }
            }
        }

        // Initialize on page load
        init();
    </script>
</body>
</html>
    """

@app.api_route("/webhook/{webhook_id}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"], response_class=JSONResponse)
@app.api_route("/webhook/{webhook_id}/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"], response_class=JSONResponse)
async def webhook_receiver(webhook_id: str, request: Request, path: str = ""):
    """Receive and store webhook requests"""
    # Parse body
    body = None
    content_type = request.headers.get("content-type", "")
    
    try:
        if "application/json" in content_type:
            body = await request.json()
        elif "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
            form_data = await request.form()
            body = dict(form_data)
        else:
            body_bytes = await request.body()
            body = body_bytes.decode('utf-8') if body_bytes else None
    except:
        body_bytes = await request.body()
        body = body_bytes.decode('utf-8') if body_bytes else None

    # Get client IP
    client_ip = request.client.host if request.client else "unknown"
    if "x-forwarded-for" in request.headers:
        client_ip = request.headers["x-forwarded-for"].split(",")[0].strip()

    # Store request data with IST timezone
    request_data = {
        "method": request.method,
        "path": f"/{path}" if path else "/",
        "headers": dict(request.headers),
        "query_params": dict(request.query_params),
        "body": body,
        "ip": client_ip,
        "timestamp": datetime.now(IST).isoformat()
    }
    
    request_id = add_request_to_webhook(webhook_id, request_data)
    
    return JSONResponse({
        "status": "success",
        "message": "Webhook received",
        "webhook_id": webhook_id,
        "request_id": request_id,
        "timestamp": request_data["timestamp"]
    })

@app.get("/api/webhook/{webhook_id}/requests")
async def get_webhook_requests_api(webhook_id: str):
    """Get all requests for a webhook"""
    requests = get_webhook_requests(webhook_id)
    return {
        "webhook_id": webhook_id,
        "count": len(requests),
        "requests": requests,
        "storage": "DynamoDB" if USE_DYNAMODB else "In-Memory"
    }

@app.delete("/api/webhook/{webhook_id}/request/{request_id}")
async def delete_request_endpoint(webhook_id: str, request_id: str):
    """Delete a specific request"""
    success = delete_request(webhook_id, request_id)
    if success:
        return {"status": "success", "message": "Request deleted"}
    raise HTTPException(status_code=404, detail="Request not found")

@app.delete("/api/webhook/{webhook_id}/clear")
async def clear_webhook_requests_endpoint(webhook_id: str):
    """Clear all requests for a webhook"""
    clear_webhook_requests(webhook_id)
    return {"status": "success", "message": "All requests cleared"}

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now(IST).isoformat(),
        "storage_backend": "DynamoDB" if USE_DYNAMODB else "In-Memory",
        "table_name": DYNAMODB_TABLE_NAME if USE_DYNAMODB else None,
        "timezone": "IST (UTC+5:30)"
    }

# Lambda handler
handler = Mangum(app)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)