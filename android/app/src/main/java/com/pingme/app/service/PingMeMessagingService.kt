package com.pingme.app.service

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.app.NotificationCompat
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import com.pingme.app.data.NotificationEntity
import com.pingme.app.data.PingMeDatabase
import com.pingme.app.ui.MainActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class PingMeMessagingService : FirebaseMessagingService() {

    override fun onCreate() {
        super.onCreate()
        createNotificationChannels()
    }

    override fun onMessageReceived(remoteMessage: RemoteMessage) {
        val title = remoteMessage.notification?.title ?: "PingMe Notification"
        val body = remoteMessage.notification?.body ?: ""
        val data = remoteMessage.data

        val exitCode = data["exitCode"]?.toIntOrNull()
        val durationSeconds = data["durationSeconds"]?.toIntOrNull()
        val stdoutTail = data["stdoutTail"]
        
        // Determine channel based on exit code or custom logic
        val channelId = when (exitCode) {
            0 -> "pingme_success"
            null -> "pingme_heartbeat" // e.g., manual pings or heartbeats
            else -> "pingme_failure"
        }
        
        val status = if (exitCode == 0) "success" else if (exitCode != null) "failure" else "info"

        // Save to Room DB
        val entity = NotificationEntity(
            title = title,
            body = body,
            exitCode = exitCode,
            durationSeconds = durationSeconds,
            stdoutTail = stdoutTail,
            customData = data.toString(),
            status = status
        )

        CoroutineScope(Dispatchers.IO).launch {
            PingMeDatabase.getDatabase(applicationContext).pingMeDao().insert(entity)
        }

        sendNotification(title, body, channelId)
    }

    override fun onNewToken(token: String) {
        // Handle token rotation, hit /api/devices/register
        // This requires accessing stored API key and Relay URL from SharedPreferences
    }

    private fun sendNotification(title: String, body: String, channelId: String) {
        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP
        }
        
        val pendingIntent = PendingIntent.getActivity(
            this, 0, intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        val notificationBuilder = NotificationCompat.Builder(this, channelId)
            .setSmallIcon(android.R.drawable.ic_dialog_info) // Replace with app icon
            .setContentTitle(title)
            .setContentText(body)
            .setAutoCancel(true)
            .setContentIntent(pendingIntent)

        val notificationManager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        notificationManager.notify(System.currentTimeMillis().toInt(), notificationBuilder.build())
    }

    private fun createNotificationChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val successChannel = NotificationChannel(
                "pingme_success",
                "Successful Jobs",
                NotificationManager.IMPORTANCE_DEFAULT
            )
            val failureChannel = NotificationChannel(
                "pingme_failure",
                "Failed Jobs",
                NotificationManager.IMPORTANCE_HIGH
            )
            val heartbeatChannel = NotificationChannel(
                "pingme_heartbeat",
                "Heartbeats",
                NotificationManager.IMPORTANCE_LOW
            )

            val notificationManager = getSystemService(NotificationManager::class.java)
            notificationManager.createNotificationChannel(successChannel)
            notificationManager.createNotificationChannel(failureChannel)
            notificationManager.createNotificationChannel(heartbeatChannel)
        }
    }
}
