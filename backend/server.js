require('dotenv').config();
const express = require('express');
const cors = require('cors');
const rateLimit = require('express-rate-limit');
const admin = require('firebase-admin');
const fs = require('fs');
const path = require('path');
const { dbRun, dbAll } = require('./database');
const { v4: uuidv4 } = require('uuid');

const app = express();
app.use(cors());
app.use(express.json());

// Initialize Firebase Admin (mocking or real if service account is provided)
let isFirebaseInitialized = false;
const serviceAccountPath = path.join(__dirname, 'serviceAccountKey.json');

if (fs.existsSync(serviceAccountPath)) {
  const serviceAccount = require(serviceAccountPath);
  admin.initializeApp({
    credential: admin.credential.cert(serviceAccount)
  });
  isFirebaseInitialized = true;
  console.log("Firebase Admin SDK initialized successfully.");
} else {
  console.warn("WARNING: serviceAccountKey.json not found. Firebase notifications will be mocked.");
}

// Authentication middleware
const authenticate = (req, res, next) => {
  const authHeader = req.headers.authorization;
  if (!authHeader || !authHeader.startsWith('Bearer ')) {
    return res.status(401).json({ error: 'Missing or invalid authorization header' });
  }
  const apiKey = authHeader.split(' ')[1];
  req.apiKey = apiKey;
  next();
};

// Rate limiting for notify endpoint: 60 requests per hour per IP/API Key
const notifyRateLimiter = rateLimit({
  windowMs: 60 * 60 * 1000, // 1 hour
  max: 60, // limit each IP/apiKey to 60 requests per windowMs
  keyGenerator: (req) => req.apiKey || req.ip,
  message: { error: 'Too many requests, please try again later.' }
});

// Endpoint: Register Device
// Accepts { fcmToken, apiKey, deviceName }
app.post('/api/devices/register', async (req, res) => {
  const { fcmToken, apiKey, deviceName } = req.body;
  
  if (!fcmToken) {
    return res.status(400).json({ error: 'fcmToken is required' });
  }

  // Use provided apiKey or generate a new one
  const actualApiKey = apiKey || uuidv4();

  try {
    await dbRun('INSERT OR IGNORE INTO devices (api_key, fcm_token, device_name) VALUES (?, ?, ?)', [
      actualApiKey, 
      fcmToken, 
      deviceName || 'Unknown Device'
    ]);
    
    res.json({ success: true, apiKey: actualApiKey });
  } catch (error) {
    console.error('Error registering device:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Endpoint: Unregister Device
app.delete('/api/devices/:fcmToken', authenticate, async (req, res) => {
  const fcmToken = req.params.fcmToken;
  try {
    const info = await dbRun('DELETE FROM devices WHERE api_key = ? AND fcm_token = ?', [req.apiKey, fcmToken]);
    res.json({ success: true, deleted: info.changes > 0 });
  } catch (error) {
    console.error('Error unregistering device:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Endpoint: Send Notification
app.post('/api/notify', authenticate, notifyRateLimiter, async (req, res) => {
  const { title, body, data } = req.body;
  const apiKey = req.apiKey;

  if (!title) {
    return res.status(400).json({ error: 'Title is required' });
  }

  try {
    // 1. Get devices for this API key
    const devices = await dbAll('SELECT fcm_token FROM devices WHERE api_key = ?', [apiKey]);

    if (devices.length === 0) {
      return res.status(404).json({ error: 'No devices registered for this API key' });
    }

    const tokens = devices.map(d => d.fcm_token);
    
    // Convert data types to strings for FCM
    const stringifiedData = {};
    if (data) {
      for (const [key, value] of Object.entries(data)) {
        stringifiedData[key] = String(value);
      }
    }

    let successCount = 0;
    let failureCount = 0;

    if (isFirebaseInitialized) {
      const message = {
        notification: {
          title: title,
          body: body || ''
        },
        data: stringifiedData,
        tokens: tokens,
      };

      const response = await admin.messaging().sendEachForMulticast(message);
      successCount = response.successCount;
      failureCount = response.failureCount;

      // Handle invalid tokens
      if (failureCount > 0) {
        response.responses.forEach(async (resp, idx) => {
          if (!resp.success) {
            const errorCode = resp.error.code;
            if (errorCode === 'messaging/registration-token-not-registered' || errorCode === 'messaging/invalid-registration-token') {
              const staleToken = tokens[idx];
              console.log(`Removing stale token: ${staleToken}`);
              await dbRun('DELETE FROM devices WHERE fcm_token = ?', [staleToken]);
            }
          }
        });
      }
    } else {
      console.log(`[MOCK] Sending FCM to ${tokens.length} devices...`);
      successCount = tokens.length;
    }

    // 2. Save notification to history
    const status = failureCount > 0 && successCount === 0 ? 'failure' : 'success';
    await dbRun(`
      INSERT INTO notifications 
      (api_key, title, body, exit_code, duration_seconds, stdout_tail, custom_data, status) 
      VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    `, [
      apiKey,
      title,
      body,
      data?.exitCode || null,
      data?.durationSeconds || null,
      data?.stdoutTail || null,
      data ? JSON.stringify(data) : null,
      status
    ]);

    res.json({ success: true, successCount, failureCount });

  } catch (error) {
    console.error('Error sending notification:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Endpoint: Notification History
app.get('/api/notifications/history', authenticate, async (req, res) => {
  const apiKey = req.apiKey;
  const limit = parseInt(req.query.limit) || 50;

  try {
    const notifications = await dbAll('SELECT * FROM notifications WHERE api_key = ? ORDER BY created_at DESC LIMIT ?', [apiKey, limit]);

    // Parse custom_data back to object
    const formatted = notifications.map(n => ({
      ...n,
      custom_data: n.custom_data ? JSON.parse(n.custom_data) : null
    }));

    res.json({ notifications: formatted });
  } catch (error) {
    console.error('Error fetching history:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => {
  console.log(`Cloud relay server listening on port ${PORT}`);
});
