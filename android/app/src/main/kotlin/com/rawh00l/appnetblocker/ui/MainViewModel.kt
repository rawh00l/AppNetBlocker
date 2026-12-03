package com.rawh00l.appnetblocker.ui

import android.app.Application
import android.net.VpnService
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.rawh00l.appnetblocker.BuildConfig
import com.rawh00l.appnetblocker.data.AndroidAppInfo
import com.rawh00l.appnetblocker.data.AndroidUpdateInfo
import com.rawh00l.appnetblocker.data.AppScanner
import com.rawh00l.appnetblocker.data.AppThemeKey
import com.rawh00l.appnetblocker.data.PrefsManager
import com.rawh00l.appnetblocker.data.UpdateChecker
import com.rawh00l.appnetblocker.vpn.FirewallVpnService
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class AppFilterMode { ALL, ACTIVE, BLOCKED }

data class MainUiState(
    val apps: List<AndroidAppInfo> = emptyList(),
    val isScanning: Boolean = true,
    val searchQuery: String = "",
    val filterMode: AppFilterMode = AppFilterMode.ALL,
    val firewallEnabled: Boolean = false,
    val themeKey: AppThemeKey = AppThemeKey.SYSTEM,
    val showSystemApps: Boolean = false,
    val autoCheckUpdates: Boolean = true,
    val isCheckingUpdates: Boolean = false,
    val updateInfo: AndroidUpdateInfo? = null,
    val showWhatsNewDialog: Boolean = false,
    val statusMessage: String? = null,
)

class MainViewModel(application: Application) : AndroidViewModel(application) {
    private val prefs = PrefsManager(application)

    private val _uiState = MutableStateFlow(
        MainUiState(
            firewallEnabled = FirewallVpnService.isRunning.value,
            themeKey = prefs.getThemeKey(),
            showSystemApps = prefs.isShowSystemApps(),
            autoCheckUpdates = prefs.isAutoCheckUpdates(),
            showWhatsNewDialog = prefs.getLastSeenVersion() != BuildConfig.VERSION_NAME,
        )
    )
    val uiState: StateFlow<MainUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            FirewallVpnService.isRunning.collect { running ->
                _uiState.update { it.copy(firewallEnabled = running) }
            }
        }
        syncVpnStateOnResume()
        refreshApps()
        if (prefs.isAutoCheckUpdates()) {
            checkForUpdates(silent = true)
        }
    }

    fun dismissWhatsNew() {
        prefs.setLastSeenVersion(BuildConfig.VERSION_NAME)
        _uiState.update { it.copy(showWhatsNewDialog = false) }
    }

    fun syncVpnStateOnResume() {
        val app = getApplication<Application>()
        val hasVpnConsent = VpnService.prepare(app) == null
        val wantEnabled = prefs.isFirewallEnabled()
        val running = FirewallVpnService.isRunning.value

        if (wantEnabled && hasVpnConsent && !running) {
            FirewallVpnService.startOrReload(app)
        } else if (!hasVpnConsent && running) {
            FirewallVpnService.stop(app)
            prefs.setFirewallEnabled(false)
            _uiState.update { it.copy(firewallEnabled = false) }
        } else {
            _uiState.update { it.copy(firewallEnabled = running && hasVpnConsent) }
        }
    }

    fun refreshApps() {
        viewModelScope.launch {
            _uiState.update { it.copy(isScanning = true) }
            val blocked = prefs.getBlockedPackages()
            val scanned = AppScanner.scanInstalledApps(
                context = getApplication(),
                blockedPackages = blocked,
                includeSystemApps = _uiState.value.showSystemApps,
            )
            _uiState.update { it.copy(apps = scanned, isScanning = false) }
        }
    }

    fun onSearchChanged(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
    }

    fun onFilterSelected(mode: AppFilterMode) {
        _uiState.update { it.copy(filterMode = mode) }
    }

    fun toggleAppBlock(packageName: String, shouldBlock: Boolean) {
        prefs.setPackageBlocked(packageName, shouldBlock)
        val app = getApplication<Application>()
        val hasVpnConsent = VpnService.prepare(app) == null

        _uiState.update { state ->
            state.copy(
                apps = state.apps.map { item ->
                    if (item.packageName == packageName) item.copy(isBlocked = shouldBlock) else item
                },
                statusMessage = if (shouldBlock) "App blocked via firewall" else "App network access restored",
            )
        }

        if (hasVpnConsent && (FirewallVpnService.isRunning.value || shouldBlock)) {
            prefs.setFirewallEnabled(true)
            FirewallVpnService.startOrReload(app)
        }
    }

    fun grantVpnAndBlockApp(packageName: String) {
        prefs.setPackageBlocked(packageName, true)
        prefs.setFirewallEnabled(true)
        _uiState.update { state ->
            state.copy(
                apps = state.apps.map { item ->
                    if (item.packageName == packageName) item.copy(isBlocked = true) else item
                },
                firewallEnabled = true,
                statusMessage = "Firewall shield enabled & app blocked",
            )
        }
        FirewallVpnService.startOrReload(getApplication())
    }

    fun setFirewallEnabled(enabled: Boolean) {
        prefs.setFirewallEnabled(enabled)
        _uiState.update {
            it.copy(
                firewallEnabled = enabled,
                statusMessage = if (enabled) "Local Firewall Shield Active" else "Local Firewall Paused",
            )
        }
        if (enabled) {
            FirewallVpnService.startOrReload(getApplication())
        } else {
            FirewallVpnService.stop(getApplication())
        }
    }

    fun restoreAllBlocked() {
        prefs.clearAllBlocked()
        _uiState.update { state ->
            state.copy(
                apps = state.apps.map { it.copy(isBlocked = false) },
                statusMessage = "Restored network access for all apps",
            )
        }
        if (FirewallVpnService.isRunning.value) {
            FirewallVpnService.startOrReload(getApplication())
        }
    }

    fun setTheme(themeKey: AppThemeKey) {
        prefs.setThemeKey(themeKey)
        _uiState.update { it.copy(themeKey = themeKey, statusMessage = "Theme switched to ${themeKey.label}") }
    }

    fun setShowSystemApps(show: Boolean) {
        prefs.setShowSystemApps(show)
        _uiState.update { it.copy(showSystemApps = show) }
        refreshApps()
    }

    fun setAutoCheckUpdates(enabled: Boolean) {
        prefs.setAutoCheckUpdates(enabled)
        _uiState.update { it.copy(autoCheckUpdates = enabled) }
    }

    fun checkForUpdates(silent: Boolean = false) {
        viewModelScope.launch {
            if (!silent) {
                _uiState.update { it.copy(isCheckingUpdates = true) }
            }
            val result = UpdateChecker.checkLatestRelease(BuildConfig.VERSION_NAME)
            val toast = when {
                silent -> null
                result.error.isNotEmpty() -> result.error
                result.hasUpdate -> "New update v${result.latestVersion} available!"
                else -> "You are up to date (v${BuildConfig.VERSION_NAME})"
            }
            _uiState.update {
                it.copy(
                    isCheckingUpdates = false,
                    updateInfo = result,
                    statusMessage = toast ?: it.statusMessage,
                )
            }
        }
    }

    fun clearStatusMessage() {
        _uiState.update { it.copy(statusMessage = null) }
    }
}
