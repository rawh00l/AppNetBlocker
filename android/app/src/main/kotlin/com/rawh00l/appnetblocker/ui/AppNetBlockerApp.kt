package com.rawh00l.appnetblocker.ui

import android.content.Intent
import android.net.Uri
import android.net.VpnService
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rawh00l.appnetblocker.BuildConfig
import com.rawh00l.appnetblocker.data.AndroidAppInfo
import com.rawh00l.appnetblocker.data.AppThemeKey
import com.rawh00l.appnetblocker.data.LegalDocs
import com.rawh00l.appnetblocker.data.UpdateChecker
import com.rawh00l.appnetblocker.ui.components.IosPillSwitch
import com.rawh00l.appnetblocker.ui.components.StatusPillBadge
import com.rawh00l.appnetblocker.ui.components.VectorCircleButton
import com.rawh00l.appnetblocker.ui.components.VectorIconKind
import com.rawh00l.appnetblocker.ui.theme.AppNetBlockerTheme
import com.rawh00l.appnetblocker.ui.theme.LocalNetBlockerColors
import kotlinx.coroutines.delay

@Composable
fun AppNetBlockerApp(
    viewModel: MainViewModel,
    onRequestVpnPermission: (Intent, () -> Unit) -> Unit,
) {
    val state by viewModel.uiState.collectAsState()
    var showSettings by remember { mutableStateOf(false) }
    var docDialogTitle by remember { mutableStateOf<String?>(null) }
    var docDialogBody by remember { mutableStateOf("") }
    val context = LocalContext.current

    AppNetBlockerTheme(themeKey = state.themeKey) {
        val colors = LocalNetBlockerColors.current

        LaunchedEffect(state.statusMessage) {
            if (state.statusMessage != null) {
                delay(2400)
                viewModel.clearStatusMessage()
            }
        }

        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(colors.bgWindow)
                .safeDrawingPadding()
        ) {
            if (!showSettings) {
                MainAppsScreen(
                    state = state,
                    onRefresh = { viewModel.refreshApps() },
                    onOpenSettings = { showSettings = true },
                    onToggleFirewall = { enable ->
                        if (enable) {
                            val prep = VpnService.prepare(context)
                            if (prep != null) {
                                onRequestVpnPermission(prep) { viewModel.setFirewallEnabled(true) }
                            } else {
                                viewModel.setFirewallEnabled(true)
                            }
                        } else {
                            viewModel.setFirewallEnabled(false)
                        }
                    },
                    onSearchChange = { viewModel.onSearchChanged(it) },
                    onFilterSelect = { viewModel.onFilterSelected(it) },
                    onToggleApp = { pkg, block ->
                        if (block) {
                            val prep = VpnService.prepare(context)
                            if (prep != null) {
                                onRequestVpnPermission(prep) {
                                    viewModel.grantVpnAndBlockApp(pkg)
                                }
                            } else {
                                viewModel.toggleAppBlock(pkg, true)
                            }
                        } else {
                            viewModel.toggleAppBlock(pkg, false)
                        }
                    },
                )
            } else {
                SettingsScreen(
                    state = state,
                    onBack = { showSettings = false },
                    onSelectTheme = { viewModel.setTheme(it) },
                    onToggleSystemApps = { viewModel.setShowSystemApps(it) },
                    onToggleAutoUpdate = { viewModel.setAutoCheckUpdates(it) },
                    onCheckUpdates = { viewModel.checkForUpdates(silent = false) },
                    onDownloadUpdate = { url ->
                        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    },
                    onRestoreAll = { viewModel.restoreAllBlocked() },
                    onOpenDoc = { title, body ->
                        docDialogTitle = title
                        docDialogBody = body
                    },
                    onOpenUrl = { url ->
                        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    },
                )
            }

            // Floating Toast Pill
            state.statusMessage?.let { msg ->
                Box(
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .padding(horizontal = 20.dp, vertical = 14.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(colors.bgSurface)
                        .border(1.dp, colors.border, RoundedCornerShape(12.dp))
                        .padding(horizontal = 16.dp, vertical = 9.dp)
                ) {
                    Text(
                        text = msg,
                        color = colors.textPrimary,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                    )
                }
            }

            // First-run Post-Update "What's New" Modal
            if (state.showWhatsNewDialog && docDialogTitle == null) {
                AlertDialog(
                    onDismissRequest = { viewModel.dismissWhatsNew() },
                    containerColor = colors.bgSurface,
                    titleContentColor = colors.textPrimary,
                    textContentColor = colors.textSecondary,
                    title = {
                        Text(
                            text = "What's New in v${BuildConfig.VERSION_NAME}",
                            fontWeight = FontWeight.Bold,
                            fontSize = 17.sp,
                        )
                    },
                    text = {
                        Column(modifier = Modifier.verticalScroll(rememberScrollState())) {
                            Text(
                                text = LegalDocs.whatsNewText(BuildConfig.VERSION_NAME, BuildConfig.BUILD_VARIANT),
                                fontSize = 12.5.sp,
                                lineHeight = 18.sp,
                                color = colors.textPrimary.copy(alpha = 0.90f),
                            )
                        }
                    },
                    confirmButton = {
                        TextButton(onClick = { viewModel.dismissWhatsNew() }) {
                            Text("Got It", color = colors.accent, fontWeight = FontWeight.Bold)
                        }
                    },
                )
            }

            // Legal / About / Release Notes Modal
            if (docDialogTitle != null) {
                AlertDialog(
                    onDismissRequest = { docDialogTitle = null },
                    containerColor = colors.bgSurface,
                    titleContentColor = colors.textPrimary,
                    textContentColor = colors.textSecondary,
                    title = {
                        Text(
                            text = docDialogTitle ?: "",
                            fontWeight = FontWeight.Bold,
                            fontSize = 17.sp,
                        )
                    },
                    text = {
                        Column(modifier = Modifier.verticalScroll(rememberScrollState())) {
                            Text(
                                text = docDialogBody,
                                fontSize = 12.5.sp,
                                lineHeight = 18.sp,
                                color = colors.textPrimary.copy(alpha = 0.88f),
                            )
                        }
                    },
                    confirmButton = {
                        TextButton(onClick = { docDialogTitle = null }) {
                            Text("Done", color = colors.accent, fontWeight = FontWeight.Bold)
                        }
                    },
                )
            }
        }
    }
}

@Composable
private fun MainAppsScreen(
    state: MainUiState,
    onRefresh: () -> Unit,
    onOpenSettings: () -> Unit,
    onToggleFirewall: (Boolean) -> Unit,
    onSearchChange: (String) -> Unit,
    onFilterSelect: (AppFilterMode) -> Unit,
    onToggleApp: (String, Boolean) -> Unit,
) {
    val colors = LocalNetBlockerColors.current
    val totalCount = state.apps.size
    val blockedCount = state.apps.count { it.isBlocked }
    val activeCount = totalCount - blockedCount

    val filteredApps = remember(state.apps, state.searchQuery, state.filterMode) {
        val q = state.searchQuery.trim().lowercase()
        state.apps.filter { app ->
            val matchesState = when (state.filterMode) {
                AppFilterMode.ALL -> true
                AppFilterMode.ACTIVE -> !app.isBlocked
                AppFilterMode.BLOCKED -> app.isBlocked
            }
            val matchesQuery = q.isEmpty() ||
                app.name.lowercase().contains(q) ||
                app.packageName.lowercase().contains(q)
            matchesState && matchesQuery
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        // Header
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "Network Access",
                    color = colors.textPrimary,
                    fontSize = 20.sp,
                    fontWeight = FontWeight.Bold,
                )
                Text(
                    text = if (state.isScanning) "Scanning installed apps..." else "$totalCount apps  •  $blockedCount blocked",
                    color = colors.textSecondary,
                    fontSize = 12.sp,
                )
            }
            VectorCircleButton(kind = VectorIconKind.REFRESH, onClick = onRefresh)
            Spacer(modifier = Modifier.width(8.dp))
            VectorCircleButton(kind = VectorIconKind.SETTINGS, onClick = onOpenSettings)
        }

        // Master Local Firewall Banner Card
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(14.dp))
                .background(colors.bgSurface)
                .border(
                    1.dp,
                    if (state.firewallEnabled) colors.green.copy(alpha = 0.35f) else colors.border,
                    RoundedCornerShape(14.dp),
                )
                .padding(horizontal = 14.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = if (state.firewallEnabled) "Firewall Shield Active" else "Firewall Shield Paused",
                    color = colors.textPrimary,
                    fontSize = 14.sp,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(
                    text = if (state.firewallEnabled) {
                        "Rootless local VPN sink isolating blocked apps"
                    } else {
                        "Enable to enforce per-app internet blocking"
                    },
                    color = colors.textSecondary,
                    fontSize = 11.5.sp,
                )
            }
            Spacer(modifier = Modifier.width(10.dp))
            IosPillSwitch(
                checked = state.firewallEnabled,
                onCheckedChange = onToggleFirewall,
            )
        }

        // Update Banner if available
        val up = state.updateInfo
        if (up != null && up.hasUpdate) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(11.dp))
                    .background(colors.accent.copy(alpha = 0.12f))
                    .border(1.dp, colors.accent.copy(alpha = 0.28f), RoundedCornerShape(11.dp))
                    .clickable(onClick = onOpenSettings)
                    .padding(horizontal = 12.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Update v${up.latestVersion} available",
                    color = colors.accent,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f),
                )
                Text(
                    text = "View",
                    color = colors.accent,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
        }

        // Search Box
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(40.dp)
                .clip(RoundedCornerShape(11.dp))
                .background(colors.bgSurface)
                .border(1.dp, colors.border, RoundedCornerShape(11.dp))
                .padding(horizontal = 12.dp),
            contentAlignment = Alignment.CenterStart,
        ) {
            if (state.searchQuery.isEmpty()) {
                Text(
                    text = "Search apps or package names...",
                    color = colors.textMuted,
                    fontSize = 13.sp,
                )
            }
            BasicTextField(
                value = state.searchQuery,
                onValueChange = onSearchChange,
                singleLine = true,
                textStyle = TextStyle(color = colors.textPrimary, fontSize = 13.sp),
                cursorBrush = SolidColor(colors.accent),
                modifier = Modifier.fillMaxWidth(),
            )
        }

        // Segmented Filter Bar
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(36.dp)
                .clip(RoundedCornerShape(10.dp))
                .background(colors.bgSurface)
                .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                .padding(3.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            FilterSegment(
                label = "All ($totalCount)",
                selected = state.filterMode == AppFilterMode.ALL,
                onClick = { onFilterSelect(AppFilterMode.ALL) },
                modifier = Modifier.weight(1f),
            )
            FilterSegment(
                label = "Active ($activeCount)",
                selected = state.filterMode == AppFilterMode.ACTIVE,
                onClick = { onFilterSelect(AppFilterMode.ACTIVE) },
                modifier = Modifier.weight(1f),
            )
            FilterSegment(
                label = "Blocked ($blockedCount)",
                selected = state.filterMode == AppFilterMode.BLOCKED,
                onClick = { onFilterSelect(AppFilterMode.BLOCKED) },
                modifier = Modifier.weight(1f),
            )
        }

        // App List
        if (state.isScanning && state.apps.isEmpty()) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = colors.accent, modifier = Modifier.size(30.dp))
            }
        } else if (filteredApps.isEmpty()) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text(
                    text = "No matching applications found",
                    color = colors.textMuted,
                    fontSize = 13.sp,
                )
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.spacedBy(7.dp),
                contentPadding = PaddingValues(bottom = 18.dp),
            ) {
                items(filteredApps, key = { it.packageName }) { app ->
                    AndroidAppRowCard(
                        app = app,
                        onToggle = { allowed -> onToggleApp(app.packageName, !allowed) },
                    )
                }
            }
        }
    }
}

@Composable
private fun FilterSegment(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = LocalNetBlockerColors.current
    Box(
        modifier = modifier
            .fillMaxSize()
            .clip(RoundedCornerShape(7.dp))
            .background(if (selected) colors.segmentActiveBg else Color.Transparent)
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            color = if (selected) colors.textPrimary else colors.textSecondary,
            fontSize = 11.5.sp,
            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
            maxLines = 1,
        )
    }
}

@Composable
private fun AndroidAppRowCard(
    app: AndroidAppInfo,
    onToggle: (Boolean) -> Unit,
) {
    val colors = LocalNetBlockerColors.current
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(13.dp))
            .background(colors.bgSurface)
            .border(1.dp, colors.border, RoundedCornerShape(13.dp))
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (app.icon != null) {
            Image(
                bitmap = app.icon,
                contentDescription = app.name,
                modifier = Modifier
                    .size(38.dp)
                    .clip(RoundedCornerShape(9.dp)),
            )
        } else {
            Box(
                modifier = Modifier
                    .size(38.dp)
                    .clip(RoundedCornerShape(9.dp))
                    .background(colors.segmentActiveBg),
            )
        }

        Spacer(modifier = Modifier.width(11.dp))

        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = app.name,
                color = colors.textPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                text = app.packageName,
                color = colors.textSecondary,
                fontSize = 10.5.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }

        Spacer(modifier = Modifier.width(8.dp))
        StatusPillBadge(isBlocked = app.isBlocked)
        Spacer(modifier = Modifier.width(10.dp))
        IosPillSwitch(
            checked = !app.isBlocked,
            onCheckedChange = onToggle,
        )
    }
}

@Composable
private fun SettingsScreen(
    state: MainUiState,
    onBack: () -> Unit,
    onSelectTheme: (AppThemeKey) -> Unit,
    onToggleSystemApps: (Boolean) -> Unit,
    onToggleAutoUpdate: (Boolean) -> Unit,
    onCheckUpdates: () -> Unit,
    onDownloadUpdate: (String) -> Unit,
    onRestoreAll: () -> Unit,
    onOpenDoc: (String, String) -> Unit,
    onOpenUrl: (String) -> Unit,
) {
    val colors = LocalNetBlockerColors.current
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            VectorCircleButton(kind = VectorIconKind.BACK, onClick = onBack)
            Spacer(modifier = Modifier.width(10.dp))
            Text(
                text = "Settings",
                color = colors.textPrimary,
                fontSize = 20.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.weight(1f),
            )
            Text(
                text = "v${BuildConfig.VERSION_NAME}",
                color = colors.accent,
                fontSize = 11.5.sp,
                fontWeight = FontWeight.Bold,
            )
        }

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // Theme Selector (2 clean rows so all 5 options fit comfortably)
            SectionHeader("APPEARANCE & THEME")
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(colors.bgSurface)
                    .border(1.dp, colors.border, RoundedCornerShape(12.dp))
                    .padding(5.dp),
                verticalArrangement = Arrangement.spacedBy(5.dp),
            ) {
                val themeRows = AppThemeKey.entries.chunked(3)
                themeRows.forEach { rowItems ->
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(34.dp),
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        rowItems.forEach { key ->
                            FilterSegment(
                                label = key.label,
                                selected = state.themeKey == key,
                                onClick = { onSelectTheme(key) },
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                }
            }

            // Preferences & Auto Updates
            SectionHeader("PREFERENCES & UPDATES")
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(13.dp))
                    .background(colors.bgSurface)
                    .border(1.dp, colors.border, RoundedCornerShape(13.dp))
                    .padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                SettingToggleRow(
                    title = "Show System Applications",
                    subtitle = "Include Android OS & background services",
                    checked = state.showSystemApps,
                    onCheckedChange = onToggleSystemApps,
                )
                SettingToggleRow(
                    title = "Auto-Check for Updates",
                    subtitle = "Check GitHub Releases quietly on launch",
                    checked = state.autoCheckUpdates,
                    onCheckedChange = onToggleAutoUpdate,
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Installed Version: v${BuildConfig.VERSION_NAME}",
                            color = colors.textPrimary,
                            fontSize = 13.5.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                        val upText = when {
                            state.isCheckingUpdates -> "Checking GitHub Releases..."
                            state.updateInfo?.error?.isNotEmpty() == true -> state.updateInfo.error
                            state.updateInfo?.hasUpdate == true -> "Update v${state.updateInfo.latestVersion} available"
                            state.updateInfo != null -> "Up to date (v${state.updateInfo.latestVersion})"
                            else -> "Tap Check to verify latest release"
                        }
                        Text(text = upText, color = colors.textSecondary, fontSize = 11.sp)
                    }
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .background(colors.segmentActiveBg)
                            .clickable(enabled = !state.isCheckingUpdates, onClick = onCheckUpdates)
                            .padding(horizontal = 12.dp, vertical = 7.dp)
                    ) {
                        Text(
                            text = if (state.isCheckingUpdates) "..." else "Check",
                            color = colors.textPrimary,
                            fontSize = 12.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                    }
                }

                val up = state.updateInfo
                if (up != null && up.hasUpdate) {
                    val url = up.apkDownloadUrl.ifEmpty { up.releaseUrl }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Box(
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(9.dp))
                                .background(colors.accent)
                                .clickable { onDownloadUpdate(url) }
                                .padding(vertical = 10.dp),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(
                                text = "Download v${up.latestVersion}",
                                color = Color.White,
                                fontSize = 12.5.sp,
                                fontWeight = FontWeight.Bold,
                            )
                        }
                        Box(
                            modifier = Modifier
                                .clip(RoundedCornerShape(9.dp))
                                .background(colors.segmentActiveBg)
                                .clickable {
                                    if (up.releaseNotes.isNotBlank()) {
                                        onOpenDoc("Release Notes — v${up.latestVersion}", up.releaseNotes)
                                    } else {
                                        onOpenUrl(up.releaseUrl)
                                    }
                                }
                                .padding(horizontal = 14.dp, vertical = 10.dp),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(
                                text = "Details",
                                color = colors.textPrimary,
                                fontSize = 12.5.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                        }
                    }
                }
            }

            // Safety Actions
            SectionHeader("FIREWALL CONTROLS")
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(colors.red.copy(alpha = 0.13f))
                    .border(1.dp, colors.red.copy(alpha = 0.30f), RoundedCornerShape(12.dp))
                    .clickable(onClick = onRestoreAll)
                    .padding(vertical = 12.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = "Restore All Blocked Apps",
                    color = colors.red,
                    fontSize = 13.5.sp,
                    fontWeight = FontWeight.Bold,
                )
            }

            // About & Legal
            SectionHeader("ABOUT & LEGAL")
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(13.dp))
                    .background(colors.bgSurface)
                    .border(1.dp, colors.border, RoundedCornerShape(13.dp))
                    .padding(horizontal = 6.dp, vertical = 6.dp),
            ) {
                LegalRow("What's New (v${BuildConfig.VERSION_NAME})") {
                    onOpenDoc("What's New in v${BuildConfig.VERSION_NAME}", LegalDocs.whatsNewText(BuildConfig.VERSION_NAME, BuildConfig.BUILD_VARIANT))
                }
                LegalRow("Downloads & Release History") {
                    onOpenUrl(UpdateChecker.GITHUB_DOWNLOADS_URL)
                }
                LegalRow("About ANB (${BuildConfig.BUILD_VARIANT.uppercase()})") {
                    onOpenDoc("About ANB", LegalDocs.aboutText(BuildConfig.VERSION_NAME, BuildConfig.BUILD_VARIANT))
                }
                LegalRow("Terms of Service") {
                    onOpenDoc("Terms of Service", LegalDocs.TERMS_OF_SERVICE)
                }
                LegalRow("Privacy Policy") {
                    onOpenDoc("Privacy Policy", LegalDocs.PRIVACY_POLICY)
                }
                LegalRow("GitHub Repository (rawh00l/AppNetBlocker)") {
                    onOpenUrl(UpdateChecker.GITHUB_REPO_URL)
                }
            }

            Spacer(modifier = Modifier.height(24.dp))
        }
    }
}

@Composable
private fun SectionHeader(title: String) {
    val colors = LocalNetBlockerColors.current
    Text(
        text = title,
        color = colors.textSecondary,
        fontSize = 11.sp,
        fontWeight = FontWeight.Bold,
        letterSpacing = 0.7.sp,
        modifier = Modifier.padding(start = 4.dp),
    )
}

@Composable
private fun SettingToggleRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    val colors = LocalNetBlockerColors.current
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                color = colors.textPrimary,
                fontSize = 13.5.sp,
                fontWeight = FontWeight.SemiBold,
            )
            Text(text = subtitle, color = colors.textSecondary, fontSize = 11.sp)
        }
        Spacer(modifier = Modifier.width(8.dp))
        IosPillSwitch(checked = checked, onCheckedChange = onCheckedChange)
    }
}

@Composable
private fun LegalRow(label: String, onClick: () -> Unit) {
    val colors = LocalNetBlockerColors.current
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(8.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 10.dp, vertical = 11.dp)
    ) {
        Text(
            text = label,
            color = colors.textPrimary,
            fontSize = 13.5.sp,
            fontWeight = FontWeight.Medium,
        )
    }
}
