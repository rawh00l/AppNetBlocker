package com.rawh00l.appnetblocker.data

import android.content.Context
import android.content.SharedPreferences

enum class AppThemeKey(val id: String, val label: String) {
    SYSTEM("system", "System"),
    OBSIDIAN("obsidian", "Obsidian"),
    AMOLED("amoled", "AMOLED"),
    MIDNIGHT("midnight", "Midnight"),
    LIGHT("light", "Light");

    companion object {
        fun fromId(id: String?): AppThemeKey {
            return entries.firstOrNull { it.id == id } ?: SYSTEM
        }
    }
}

class PrefsManager(context: Context) {
    private val prefs: SharedPreferences =
        context.applicationContext.getSharedPreferences("appnetblocker_prefs", Context.MODE_PRIVATE)

    fun getBlockedPackages(): Set<String> {
        return prefs.getStringSet(KEY_BLOCKED_PACKAGES, emptySet())?.toSet() ?: emptySet()
    }

    fun setBlockedPackages(packages: Set<String>) {
        prefs.edit().putStringSet(KEY_BLOCKED_PACKAGES, packages.toSet()).apply()
    }

    fun setPackageBlocked(packageName: String, blocked: Boolean): Set<String> {
        val updated = getBlockedPackages().toMutableSet()
        if (blocked) updated.add(packageName) else updated.remove(packageName)
        setBlockedPackages(updated)
        return updated
    }

    fun clearAllBlocked(): Set<String> {
        setBlockedPackages(emptySet())
        return emptySet()
    }

    fun isFirewallEnabled(): Boolean = prefs.getBoolean(KEY_FIREWALL_ENABLED, false)
    fun setFirewallEnabled(enabled: Boolean) {
        prefs.edit().putBoolean(KEY_FIREWALL_ENABLED, enabled).apply()
    }

    fun getThemeKey(): AppThemeKey = AppThemeKey.fromId(prefs.getString(KEY_THEME, AppThemeKey.SYSTEM.id))
    fun setThemeKey(theme: AppThemeKey) {
        prefs.edit().putString(KEY_THEME, theme.id).apply()
    }

    fun isShowSystemApps(): Boolean = prefs.getBoolean(KEY_SHOW_SYSTEM, false)
    fun setShowSystemApps(show: Boolean) {
        prefs.edit().putBoolean(KEY_SHOW_SYSTEM, show).apply()
    }

    fun isAutoCheckUpdates(): Boolean = prefs.getBoolean(KEY_AUTO_UPDATES, true)
    fun setAutoCheckUpdates(enabled: Boolean) {
        prefs.edit().putBoolean(KEY_AUTO_UPDATES, enabled).apply()
    }

    fun getLastSeenVersion(): String = prefs.getString(KEY_LAST_SEEN_VERSION, "") ?: ""
    fun setLastSeenVersion(version: String) {
        prefs.edit().putString(KEY_LAST_SEEN_VERSION, version).apply()
    }

    companion object {
        private const val KEY_BLOCKED_PACKAGES = "blocked_packages"
        private const val KEY_FIREWALL_ENABLED = "firewall_enabled"
        private const val KEY_THEME = "theme_key"
        private const val KEY_SHOW_SYSTEM = "show_system_apps"
        private const val KEY_AUTO_UPDATES = "auto_check_updates"
        private const val KEY_LAST_SEEN_VERSION = "last_seen_version"
    }
}
