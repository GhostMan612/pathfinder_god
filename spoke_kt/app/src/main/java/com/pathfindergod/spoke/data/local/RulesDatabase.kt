// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase
import androidx.sqlite.db.SupportSQLiteOpenHelper

@Database(
    entities = [RulesMetaAnchor::class],
    version = 2,
    exportSchema = false,
)
abstract class RulesDatabase : RoomDatabase() {
    abstract fun ruleFtsDao(): RuleFtsDao

    companion object {
        const val FILE_NAME = "pathfinder_rag.db"

        private val V0_TO_V2 = object : Migration(0, 2) {
            override fun migrate(db: SupportSQLiteDatabase) = Unit
        }

        private val V1_TO_V2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) = Unit
        }

        fun open(
            context: Context,
            factory: SupportSQLiteOpenHelper.Factory = NgaSQLiteOpenHelperFactory(),
            name: String = FILE_NAME,
        ): RulesDatabase =
            Room.databaseBuilder(context, RulesDatabase::class.java, name)
                .openHelperFactory(factory)
                .addMigrations(V0_TO_V2, V1_TO_V2)
                .build()

        @Volatile
        private var instance: RulesDatabase? = null

        fun get(context: Context): RulesDatabase =
            instance ?: synchronized(this) {
                instance ?: open(context.applicationContext).also { instance = it }
            }
    }
}
