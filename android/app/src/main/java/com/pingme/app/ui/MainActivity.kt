package com.pingme.app.ui

import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.pingme.app.data.PingMeDatabase
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // setContentView(R.layout.activity_main)

        // On app launch, we should sync history
        syncHistory()
    }

    private fun syncHistory() {
        lifecycleScope.launch {
            // 1. Fetch from Room
            val dao = PingMeDatabase.getDatabase(this@MainActivity).pingMeDao()
            val localNotifications = dao.getAllNotifications()

            // 2. Fetch from API (Assume ApiService is initialized with Retrofit)
            // val apiService = RetrofitClient.apiService
            // val response = apiService.getHistory("Bearer $storedApiKey")
            // if (response.isSuccessful) {
            //     val remoteNotifications = response.body()?.notifications ?: emptyList()
            //     // Compare and insert missing
            // }
        }
    }

    // QR Scanning would go here using CameraX and ML Kit / ZXing
    private fun startQrScanner() {
        // ...
    }
}
