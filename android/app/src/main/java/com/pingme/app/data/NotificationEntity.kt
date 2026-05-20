package com.pingme.app.data

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notifications")
data class NotificationEntity(
    @PrimaryKey(autoGenerate = true) val id: Int = 0,
    val title: String,
    val body: String?,
    val exitCode: Int?,
    val durationSeconds: Int?,
    val stdoutTail: String?,
    val customData: String?,
    val status: String?,
    val timestamp: Long = System.currentTimeMillis()
)
