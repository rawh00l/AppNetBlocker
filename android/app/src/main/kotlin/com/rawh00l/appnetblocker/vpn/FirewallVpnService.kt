package com.rawh00l.appnetblocker.vpn

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.VpnService
import android.os.Build
import android.os.ParcelFileDescriptor
import android.util.Log
import com.rawh00l.appnetblocker.MainActivity
import com.rawh00l.appnetblocker.R
import com.rawh00l.appnetblocker.data.PrefsManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.io.FileInputStream

/**
 * Rootless Local VpnService Firewall:
 * Uses allowlist isolation (Builder.addAllowedApplication) so ONLY blocked apps
 * enter the local blackhole TUN interface, leaving all allowed apps untouched.
 */
class FirewallVpnService : VpnService() {

    private var vpnInterface: ParcelFileDescriptor? = null
    private var drainJob: Job? = null
    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                PrefsManager(this).setFirewallEnabled(false)
                stopFirewall()
                return START_NOT_STICKY
            }
            ACTION_START, ACTION_RELOAD, null -> {
                val prefs = PrefsManager(this)
                val blocked = prefs.getBlockedPackages()

                // Foreground notification must be posted promptly after startForegroundService()
                startForegroundWithNotification(blocked.size)

                // Verify VPN permission is still granted
                if (prepare(this) != null) {
                    Log.w(TAG, "VPN permission missing/revoked; stopping firewall.")
                    prefs.setFirewallEnabled(false)
                    stopFirewall()
                    return START_NOT_STICKY
                }

                val established = rebuildVpnTunnel(blocked)
                if (established) {
                    prefs.setFirewallEnabled(true)
                    _isRunning.value = true
                } else {
                    prefs.setFirewallEnabled(false)
                    stopFirewall()
                }
                return START_STICKY
            }
        }
        return START_NOT_STICKY
    }

    private fun startForegroundWithNotification(blockedCount: Int) {
        try {
            val manager = getSystemService(NotificationManager::class.java)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                val channel = NotificationChannel(
                    CHANNEL_ID,
                    "AppNetBlocker Firewall",
                    NotificationManager.IMPORTANCE_LOW
                ).apply {
                    description = "Active local no-root firewall protection"
                    setShowBadge(false)
                }
                manager.createNotificationChannel(channel)
            }

            val openIntent = PendingIntent.getActivity(
                this,
                0,
                Intent(this, MainActivity::class.java),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
            )

            val stopIntent = PendingIntent.getService(
                this,
                1,
                Intent(this, FirewallVpnService::class.java).apply { action = ACTION_STOP },
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
            )

            val statusText = if (blockedCount == 1) {
                "Firewall active • 1 app blocked"
            } else {
                "Firewall active • $blockedCount apps blocked"
            }

            val notification = Notification.Builder(this, CHANNEL_ID)
                .setContentTitle("AppNetBlocker")
                .setContentText(statusText)
                .setSmallIcon(R.drawable.ic_shield_notif)
                .setOngoing(true)
                .setContentIntent(openIntent)
                .addAction(
                    Notification.Action.Builder(
                        null,
                        "Turn Off",
                        stopIntent
                    ).build()
                )
                .build()

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
                startForeground(
                    NOTIFICATION_ID,
                    notification,
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
                )
            } else {
                startForeground(NOTIFICATION_ID, notification)
            }
        } catch (t: Throwable) {
            Log.e(TAG, "Failed to post foreground notification", t)
        }
    }

    private fun rebuildVpnTunnel(blockedPackages: Set<String>): Boolean {
        closeTunnel()

        return try {
            val builder = Builder()
                .setSession("AppNetBlocker Local Firewall")
                .setMtu(1500)
                .addAddress("10.215.173.1", 32)
                .addRoute("0.0.0.0", 0)
                .addDnsServer("10.215.173.2")

            // Add IPv6 sink safely (some networks/OEM kernels reject IPv6 routes)
            try {
                builder.addAddress("fd00:1:fd00::1", 128)
                builder.addRoute("::", 0)
            } catch (e: Throwable) {
                Log.w(TAG, "Skipping IPv6 TUN route: ${e.message}")
            }

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                builder.setMetered(false)
            }

            var routedCount = 0
            for (pkg in blockedPackages) {
                if (pkg == packageName) continue
                try {
                    builder.addAllowedApplication(pkg)
                    routedCount++
                } catch (_: Throwable) {
                    // Package may have been uninstalled
                }
            }

            // If 0 user apps are blocked, add only self so NO other app's traffic is intercepted
            if (routedCount == 0) {
                try {
                    builder.addAllowedApplication(packageName)
                } catch (_: Throwable) {
                }
            }

            val fd = builder.establish() ?: run {
                Log.e(TAG, "VpnService.Builder.establish() returned null")
                return false
            }

            vpnInterface = fd
            drainJob = serviceScope.launch {
                val packet = ByteArray(32767)
                try {
                    FileInputStream(fd.fileDescriptor).use { input ->
                        while (isActive) {
                            val len = input.read(packet)
                            if (len < 0) break
                            // Simply discard packet into local blackhole
                        }
                    }
                } catch (_: Throwable) {
                    // Tunnel closed or reconfigured cleanly
                }
            }
            true
        } catch (t: Throwable) {
            Log.e(TAG, "Failed to establish local VPN firewall tunnel", t)
            false
        }
    }

    private fun closeTunnel() {
        drainJob?.cancel()
        drainJob = null
        try {
            vpnInterface?.close()
        } catch (_: Throwable) {
        }
        vpnInterface = null
    }

    private fun stopFirewall() {
        _isRunning.value = false
        closeTunnel()
        try {
            stopForeground(STOP_FOREGROUND_REMOVE)
        } catch (_: Throwable) {
        }
        stopSelf()
    }

    override fun onRevoke() {
        PrefsManager(this).setFirewallEnabled(false)
        stopFirewall()
        super.onRevoke()
    }

    override fun onDestroy() {
        _isRunning.value = false
        closeTunnel()
        serviceScope.cancel()
        super.onDestroy()
    }

    companion object {
        private const val TAG = "FirewallVpnService"
        const val ACTION_START = "com.rawh00l.appnetblocker.START_VPN"
        const val ACTION_RELOAD = "com.rawh00l.appnetblocker.RELOAD_VPN"
        const val ACTION_STOP = "com.rawh00l.appnetblocker.STOP_VPN"

        private const val CHANNEL_ID = "appnetblocker_firewall_channel"
        private const val NOTIFICATION_ID = 1001

        private val _isRunning = MutableStateFlow(false)
        val isRunning: StateFlow<Boolean> = _isRunning.asStateFlow()

        fun startOrReload(context: Context) {
            val intent = Intent(context, FirewallVpnService::class.java).apply {
                action = ACTION_RELOAD
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(intent)
            } else {
                context.startService(intent)
            }
        }

        fun stop(context: Context) {
            val intent = Intent(context, FirewallVpnService::class.java).apply {
                action = ACTION_STOP
            }
            try {
                context.startService(intent)
            } catch (_: Throwable) {
                _isRunning.value = false
            }
        }
    }
}
