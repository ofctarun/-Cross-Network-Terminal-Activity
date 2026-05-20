package com.pingme.app.data

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST

data class RegisterRequest(val fcmToken: String, val apiKey: String, val deviceName: String)
data class RegisterResponse(val success: Boolean, val apiKey: String)

interface ApiService {
    @POST("/api/devices/register")
    suspend fun registerDevice(@Body request: RegisterRequest): Response<RegisterResponse>

    @GET("/api/notifications/history")
    suspend fun getHistory(@Header("Authorization") authHeader: String): Response<Any>
}
