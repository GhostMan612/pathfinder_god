// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

import android.content.Context
import java.io.File
import java.io.FileOutputStream
import java.util.zip.GZIPInputStream
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

object DatabaseAssetManager {
    const val ASSET_PATH = "rules/pathfinder_rag_rules.bin"
    const val BUNDLE_VERSION = 4

    private val lock = Any()

    suspend fun ensureExtracted(context: Context): File =
        withContext(Dispatchers.IO) {
            synchronized(lock) {
                val out = context.getDatabasePath(RulesDatabase.FILE_NAME)
                val marker = File(out.parentFile, "${RulesDatabase.FILE_NAME}.v$BUNDLE_VERSION")
                if (out.exists() && marker.exists()) {
                    return@synchronized out
                }
                out.parentFile?.mkdirs()
                File(out.path + "-wal").delete()
                File(out.path + "-shm").delete()
                File(out.path + "-journal").delete()
                val tmp = File(out.path + ".tmp")
                if (tmp.exists()) {
                    tmp.delete()
                }
                try {
                    context.assets.open(ASSET_PATH).use { raw ->
                        GZIPInputStream(raw, 64 * 1024).use { gz ->
                            FileOutputStream(tmp).use { dst ->
                                gz.copyTo(dst, 64 * 1024)
                            }
                        }
                    }
                    if (!tmp.renameTo(out)) {
                        tmp.inputStream().use { src ->
                            FileOutputStream(out).use { dst ->
                                src.copyTo(dst, 64 * 1024)
                            }
                        }
                        tmp.delete()
                    }
                    marker.createNewFile()
                } catch (e: Exception) {
                    tmp.delete()
                    throw e
                }
                out
            }
        }
}
