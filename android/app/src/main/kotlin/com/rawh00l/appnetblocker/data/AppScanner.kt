package com.rawh00l.appnetblocker.data

import android.Manifest
import android.content.Context
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.drawable.BitmapDrawable
import android.graphics.drawable.Drawable
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class AndroidAppInfo(
    val packageName: String,
    val name: String,
    val versionName: String,
    val isSystemApp: Boolean,
    val isBlocked: Boolean,
    val icon: ImageBitmap?,
)

object AppScanner {

    suspend fun scanInstalledApps(
        context: Context,
        blockedPackages: Set<String>,
        includeSystemApps: Boolean,
    ): List<AndroidAppInfo> = withContext(Dispatchers.IO) {
        val pm = context.packageManager
        val selfPkg = context.packageName
        val packages = pm.getInstalledPackages(PackageManager.GET_PERMISSIONS)

        val result = ArrayList<AndroidAppInfo>(packages.size)

        for (pkgInfo in packages) {
            val appInfo = pkgInfo.applicationInfo ?: continue
            val pkgName = pkgInfo.packageName
            if (pkgName == selfPkg) continue

            val isSystem = (appInfo.flags and ApplicationInfo.FLAG_SYSTEM) != 0
            if (isSystem && !includeSystemApps) {
                val isUpdatedSystem = (appInfo.flags and ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0
                val hasLauncher = pm.getLaunchIntentForPackage(pkgName) != null
                if (!isUpdatedSystem && !hasLauncher) continue
            }

            val requestedPerms = pkgInfo.requestedPermissions
            val usesInternet = requestedPerms?.any { it == Manifest.permission.INTERNET } == true
            if (!usesInternet) continue

            val label = try {
                pm.getApplicationLabel(appInfo).toString().trim()
            } catch (_: Exception) {
                pkgName
            }.ifEmpty { pkgName }

            val iconBitmap = try {
                drawableToImageBitmap(pm.getApplicationIcon(appInfo))
            } catch (_: Exception) {
                null
            }

            result.add(
                AndroidAppInfo(
                    packageName = pkgName,
                    name = label,
                    versionName = pkgInfo.versionName ?: "",
                    isSystemApp = isSystem,
                    isBlocked = blockedPackages.contains(pkgName),
                    icon = iconBitmap,
                )
            )
        }

        result.sortedBy { it.name.lowercase() }
    }

    private fun drawableToImageBitmap(drawable: Drawable, sizePx: Int = 96): ImageBitmap {
        if (drawable is BitmapDrawable && drawable.bitmap != null) {
            val bmp = drawable.bitmap
            if (bmp.width == sizePx && bmp.height == sizePx) {
                return bmp.asImageBitmap()
            }
        }
        val bitmap = Bitmap.createBitmap(sizePx, sizePx, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        drawable.setBounds(0, 0, canvas.width, canvas.height)
        drawable.draw(canvas)
        return bitmap.asImageBitmap()
    }
}
