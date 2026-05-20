package com.pingme.app.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

@Database(entities = [NotificationEntity::class], version = 1, exportSchema = false)
abstract class PingMeDatabase : RoomDatabase() {
    abstract fun pingMeDao(): PingMeDao

    companion object {
        @Volatile
        private var INSTANCE: PingMeDatabase? = null

        fun getDatabase(context: Context): PingMeDatabase {
            return INSTANCE ?: synchronized(this) {
                val instance = Room.databaseBuilder(
                    context.applicationContext,
                    PingMeDatabase::class.java,
                    "pingme_database"
                ).build()
                INSTANCE = instance
                instance
            }
        }
    }
}
