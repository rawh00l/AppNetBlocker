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
import com.rawh00l.appnetblocker.MainActivity
import com.rawh00l.appnetblocker.data.PrefsManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.io.FileInputStream
import java.nio.ByteBuffer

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
                PrefsManager(this).setFirewallEnabled(true)
                val prefs = PrefsManager(this)
                val blocked = prefs.getBlockedPackages()
                startForegroundWithNotification(blocked.size)
                rebuildVpnTunnel(blocked)
                return START_STICKY
            }
        }
        return START_NOT_STICKY
    }

    private fun startForegroundWithNotification(blockedCount: Int) {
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
            .setSmallIcon(android.R.drawable.ic_lock_lock)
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
    }

    private fun rebuildVpnTunnel(blockedPackages: Set<String>) {
        closeTunnel()

        val builder = Builder()
            .setSession("AppNetBlocker Local Firewall")
            .setMtu(1500)
            .addAddress("10.8.0.2", 32)
            .addAddress("fd00:1::2", 128)
            .addRoute("0.0.0.0", 0)
            .addRoute("::", 0)
            .addDnsServer("127.0.0.1")

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            builder.setMetered(false)
        }

        var routedCount = 0
        for (pkg in blockedPackages) {
            if (pkg == packageName) continue
            try {
                builder.addAllowedApplication(pkg)
                routedCount++
            } catch (_: Exception) {
                // Package may have been uninstalled
            }
        }

        // When 0 apps are blocked, route only self-dummy or skip routing user apps so
        // allowed apps connect natively with zero interference while shield stays ready.
        if (routedCount == 0) {
            try {
                builder.addAllowedApplication(packageName)
            } catch (_: Exception) {
            }
        }

        vpnInterface = builder.establish()
        val fd = vpnInterface ?: return

        // Drain and discard packets sent into the local blackhole TUN interface
        drainJob = serviceScope.launch {
            val buffer = ByteBuffer.allocate(32767)
            try {
                FileInputStream(fd.fileDescriptor).use { input ->
                    val channel = input.channel
                    while (isActive) {
                        buffer.clear()
                        val readBytes = channel.read(buffer)
                        if (readBytes < 0) break
                    }
                }
            } catch (_: Exception) {
                // Tunnel closed or reconfigured
            }
        }
    }

    private fun closeTunnel() {
        drainJob?.cancel()
        drainJob = null
        try {
            vpnInterface?.close()
        } catch (_: Exception) {
        }
        vpnInterface = null
    }

    private fun stopFirewall() {
        closeTunnel()
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    override fun onRevoke() {
        PrefsManager(this).setFirewallEnabled(false)
        stopFirewall()
        super.onRevoke()
    }

    override fun onDestroy() {
        closeTunnel()
        serviceScope.cancel()
        super.onDestroy()
    }

    companion object {
        const val ACTION_START = "com.rawh00l.appnetblocker.START_VPN"
        const val ACTION_RELOAD = "com.rawh00l.appnetblocker.RELOAD_VPN"
        const val ACTION_STOP = "com.rawh00l.appnetblocker.STOP_VPN"

        private const val CHANNEL_ID = "appnetblocker_firewall_channel"
        private const val NOTIFICATION_ID = 1001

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
            context.startService(intent)
        }
    }
}
