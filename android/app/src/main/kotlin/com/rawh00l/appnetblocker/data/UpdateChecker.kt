package com.rawh00l.appnetblocker.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

data class AndroidUpdateInfo(
    val hasUpdate: Boolean,
    val currentVersion: String,
    val latestVersion: String,
    val releaseUrl: String,
    val apkDownloadUrl: String = "",
    val releaseNotes: String = "",
    val error: String = "",
)

object UpdateChecker {
    const val GITHUB_REPO_URL = "https://github.com/rawh00l/AppNetBlocker"
    const val GITHUB_RELEASES_URL = "$GITHUB_REPO_URL/releases"
    private const val GITHUB_RELEASES_API = "https://api.github.com/repos/rawh00l/AppNetBlocker/releases/latest"

    fun parseVersion(version: String): List<Int> {
        val clean = version.trim().removePrefix("v").removePrefix("V")
        val parts = clean.split(".").map { token ->
            token.filter { it.isDigit() }.toIntOrNull() ?: 0
        }.toMutableList()
        while (parts.size < 3) parts.add(0)
        return parts.take(3)
    }

    fun isNewer(latest: String, current: String): Boolean {
        val a = parseVersion(latest)
        val b = parseVersion(current)
        for (i in 0 until 3) {
            if (a[i] > b[i]) return true
            if (a[i] < b[i]) return false
        }
        return false
    }

    suspend fun checkLatestRelease(currentVersion: String): AndroidUpdateInfo = withContext(Dispatchers.IO) {
        var conn: HttpURLConnection? = null
        try {
            conn = (URL(GITHUB_RELEASES_API).openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 7000
                readTimeout = 7000
                setRequestProperty("Accept", "application/vnd.github+json")
                setRequestProperty("User-Agent", "AppNetBlocker-Android/$currentVersion")
            }
            val code = conn.responseCode
            if (code == 404) {
                return@withContext AndroidUpdateInfo(
                    hasUpdate = false,
                    currentVersion = currentVersion,
                    latestVersion = currentVersion,
                    releaseUrl = GITHUB_RELEASES_URL,
                    error = "No published releases found yet on GitHub.",
                )
            }
            if (code !in 200..299) {
                return@withContext AndroidUpdateInfo(
                    hasUpdate = false,
                    currentVersion = currentVersion,
                    latestVersion = currentVersion,
                    releaseUrl = GITHUB_RELEASES_URL,
                    error = "Update check failed (HTTP $code).",
                )
            }

            val body = conn.inputStream.bufferedReader().use { it.readText() }
            val json = JSONObject(body)
            val tagName = json.optString("tag_name", currentVersion)
            val latestClean = tagName.removePrefix("v").removePrefix("V")
            val htmlUrl = json.optString("html_url", GITHUB_RELEASES_URL)
            val notes = json.optString("body", "")

            var apkUrl = ""
            val assets = json.optJSONArray("assets")
            if (assets != null) {
                for (i in 0 until assets.length()) {
                    val asset = assets.optJSONObject(i) ?: continue
                    val name = asset.optString("name", "")
                    if (name.endsWith(".apk", ignoreCase = true)) {
                        apkUrl = asset.optString("browser_download_url", "")
                        break
                    }
                }
            }

            AndroidUpdateInfo(
                hasUpdate = isNewer(latestClean, currentVersion),
                currentVersion = currentVersion,
                latestVersion = latestClean,
                releaseUrl = htmlUrl,
                apkDownloadUrl = apkUrl,
                releaseNotes = notes,
            )
        } catch (e: Exception) {
            AndroidUpdateInfo(
                hasUpdate = false,
                currentVersion = currentVersion,
                latestVersion = currentVersion,
                releaseUrl = GITHUB_RELEASES_URL,
                error = "Could not check updates: ${e.localizedMessage ?: "Network unavailable"}",
            )
        } finally {
            conn?.disconnect()
        }
    }
}
