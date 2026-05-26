package com.example

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.*
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.ui.draw.drawBehind
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.automirrored.filled.DirectionsBike
import androidx.compose.material.icons.automirrored.filled.DirectionsRun
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.launch
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.google.android.gms.maps.CameraUpdateFactory
import com.google.android.gms.maps.model.CameraPosition
import com.google.android.gms.maps.model.LatLng
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.Marker
import com.google.maps.android.compose.MarkerState
import com.google.maps.android.compose.rememberCameraPositionState

@Composable
fun BikeNetMap(latitude: Double, longitude: Double, title: String, message: String) {
    // Die aktuelle Position, die vom ESP32 empfangen wurde
    val currentPosition = LatLng(latitude, longitude)
    
    // Speicherzustand für die Kameraposition der Karte
    val cameraPositionState = rememberCameraPositionState {
        position = CameraPosition.fromLatLngZoom(currentPosition, 15f)
    }

    // Dieser Effekt sorgt dafür, dass die Karte bei neuen Koordinaten automatisch dorthin scrollt
    LaunchedEffect(currentPosition) {
        cameraPositionState.animate(
            CameraUpdateFactory.newLatLngZoom(currentPosition, 15f)
        )
    }

    // Die eigentliche Karten-Komponente
    GoogleMap(
        modifier = Modifier
            .fillMaxWidth()
            .height(300.dp), // Höhe der Karte im UI
        cameraPositionState = cameraPositionState
    ) {
        // Platziert einen Marker auf der Karte
        Marker(
            state = MarkerState(position = currentPosition),
            title = title,
            snippet = message
        )
    }
}
// Primary Color Tokens for BikeNET Neon Velo Theme (High Density Material 3 Theme)
val VeloBackground = Color(0xFFFEF7FF)  // Light background
val VeloSurface = Color(0xFFF3EDF7)     // Soft violet-gray container surface (e.g., Device info card)
val VeloPrimary = Color(0xFF6750A4)     // M3 Primary Purple
val VeloPrimaryContainer = Color(0xFFE8DEF8) // Lavender active background
val VeloBorder = Color(0xFFCAC4D0)      // Subtle medium-light gray border
val VeloTextPrimary = Color(0xFF1D1B20) // Deep charcoal dark text
val VeloTextSecondary = Color(0xFF49454F)// Soft dark violet-gray secondary text
val VeloRed = Color(0xFFB3261E)         // M3 Standard Error Red
val VeloNeonGreen = Color(0xFF22C55E)   // Accessible Green
val VeloNeonBlue = Color(0xFF0284C7)    // Accessible Blue
val VeloNeonOrange = Color(0xFFD97706)  // Accessible Amber/Orange

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            BikeNetTheme {
                Scaffold(
                    modifier = Modifier.fillMaxSize()
                ) { innerPadding ->
                    BikeNetAppScreen(
                        modifier = Modifier
                            .fillMaxSize()
                            .background(VeloBackground)
                            .padding(innerPadding)
                    )
                }
            }
        }
    }
}

@Composable
fun BikeNetTheme(content: @Composable () -> Unit) {
    val lightColors = lightColorScheme(
        primary = VeloPrimary,
        secondary = VeloNeonBlue,
        tertiary = VeloNeonOrange,
        background = VeloBackground,
        surface = VeloSurface,
        onBackground = VeloTextPrimary,
        onSurface = VeloTextPrimary,
        error = VeloRed,
        outline = VeloBorder
    )
    MaterialTheme(
        colorScheme = lightColors,
        content = content
    )
}

@Composable
fun BikeNetAppScreen(
    modifier: Modifier = Modifier,
    viewModel: BikeNetViewModel = viewModel()
) {
    val context = LocalContext.current
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()

    var hasPermissionsState by remember { mutableStateOf(checkHasPermissions(context)) }
    var showLogsConsole by remember { mutableStateOf(true) }

    // Launcher for runtime permissions
    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestMultiplePermissions()
    ) { permissions ->
        val granted = permissions.values.all { it }
        hasPermissionsState = granted
        if (granted) {
            Toast.makeText(context, "Berechtigungen erteilt!", Toast.LENGTH_SHORT).show()
            viewModel.addLog("Bluetooth-Berechtigungen vom Benutzer freigegeben.")
        } else {
            Toast.makeText(context, "Bluetooth-Berechtigungen verweigert. Scan nicht möglich.", Toast.LENGTH_LONG).show()
            viewModel.addLog("Rechte verweigert. BLE-Scan blockiert.")
        }
    }

    LaunchedEffect(hasPermissionsState) {
        if (!hasPermissionsState) {
            viewModel.addLog("Initialer Status: Berechtigungen fehlen. Bitte freigeben.")
        } else {
            viewModel.addLog("Bluetooth-Zustand bereit.")
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // App Header Toolbar Area
        AppHeader()

        // Toggle Switch Area (Simulation Mode vs Real BLE Connection)
        ConnectionModeToggle(
            isMock = uiState.isMockMode,
            onModeChanged = { isSimulated ->
                viewModel.toggleMockMode(isSimulated)
            }
        )

        // Connectivity Status Dashboard Widget
        StatusWidget(
            status = uiState.status,
            deviceName = uiState.deviceName ?: "BikeNET_ESP32",
            deviceAddress = uiState.deviceAddress,
            errorMessage = uiState.errorMessage,
            isMock = uiState.isMockMode,
            hasPermission = hasPermissionsState,
            onActionClick = {
                if (hasPermissionsState) {
                    when (uiState.status) {
                        BLEStatus.IDLE, BLEStatus.DISCONNECTED, BLEStatus.ERROR, BLEStatus.BLUETOOTH_DISABLED -> {
                            viewModel.startConnectionProcess()
                        }
                        else -> {
                            viewModel.disconnect()
                        }
                    }
                } else {
                    // Request corresponding permissions dynamically
                    val permissionsNeeded = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                        arrayOf(
                            Manifest.permission.BLUETOOTH_SCAN,
                            Manifest.permission.BLUETOOTH_CONNECT
                        )
                    } else {
                        arrayOf(
                            Manifest.permission.ACCESS_FINE_LOCATION,
                            Manifest.permission.ACCESS_COARSE_LOCATION
                        )
                    }
                    permissionLauncher.launch(permissionsNeeded)
                }
            }
        )

        // Haupt-Telemetrie-Anzeige
        TelemetryDisplay(
            receivedData = uiState.receivedData,
            status = uiState.status
        )

        // Logs and Console Section
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.List,
                        contentDescription = "Logs",
                        tint = VeloTextSecondary,
                        modifier = Modifier.size(18.dp)
                    )
                    Text(
                        text = "System-Protokoll & Verlauf",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = VeloTextPrimary
                    )
                }

                TextButton(
                    onClick = { showLogsConsole = !showLogsConsole },
                    colors = ButtonDefaults.textButtonColors(contentColor = VeloPrimary)
                ) {
                    Text(if (showLogsConsole) "Verbergen" else "Anzeigen")
                }
            }

            AnimatedVisibility(
                visible = showLogsConsole,
                enter = expandVertically() + fadeIn(),
                exit = shrinkVertically() + fadeOut(),
                modifier = Modifier.fillMaxSize()
            ) {
                LogsConsoleView(
                    logs = uiState.logs,
                    history = uiState.history
                )
            }
        }
    }
}

@Composable
fun AppHeader() {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(Brush.linearGradient(listOf(VeloPrimary, VeloNeonBlue)))
                    .padding(8.dp),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = Icons.AutoMirrored.Filled.DirectionsBike,
                    contentDescription = "Bike Icon",
                    tint = Color.White,
                    modifier = Modifier.size(24.dp)
                )
            }
            Column {
                Text(
                    text = "VeloNET Link",
                    fontSize = 20.sp,
                    fontWeight = FontWeight.Black,
                    letterSpacing = 1.sp,
                    color = VeloTextPrimary
                )
                Text(
                    text = "BikeNET_ESP32 Empfänger",
                    fontSize = 11.sp,
                    color = VeloPrimary,
                    fontWeight = FontWeight.SemiBold
                )
            }
        }

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            modifier = Modifier
                .clip(RoundedCornerShape(16.dp))
                .background(VeloPrimaryContainer)
                .padding(horizontal = 10.dp, vertical = 4.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(6.dp)
                    .clip(CircleShape)
                    .background(VeloNeonGreen)
            )
            Text(
                text = "ONLINE",
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
                color = VeloTextPrimary
            )
        }
    }
}

@Composable
fun ConnectionModeToggle(
    isMock: Boolean,
    onModeChanged: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(VeloSurface)
            .border(1.dp, VeloBorder, RoundedCornerShape(12.dp))
            .padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        val mockBgColor by animateColorAsState(
            targetValue = if (isMock) VeloPrimaryContainer else Color.Transparent,
            label = "mockBg"
        )
        val mockBorderColor by animateColorAsState(
            targetValue = if (isMock) VeloPrimary else Color.Transparent,
            label = "mockBorder"
        )

        val bleBgColor by animateColorAsState(
            targetValue = if (!isMock) VeloPrimaryContainer else Color.Transparent,
            label = "bleBg"
        )
        val bleBorderColor by animateColorAsState(
            targetValue = if (!isMock) VeloPrimary else Color.Transparent,
            label = "bleBorder"
        )

        Box(
            modifier = Modifier
                .weight(1f)
                .clip(RoundedCornerShape(8.dp))
                .background(bleBgColor)
                .border(1.dp, bleBorderColor, RoundedCornerShape(8.dp))
                .clickable { onModeChanged(false) }
                .padding(vertical = 12.dp),
            contentAlignment = Alignment.Center
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Icon(
                    imageVector = Icons.Default.Bluetooth,
                    contentDescription = "Echtes BLE-Gerät",
                    tint = if (!isMock) VeloPrimary else VeloTextSecondary,
                    modifier = Modifier.size(16.dp)
                )
                Text(
                    text = "Echtes BLE (ESP32)",
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    color = if (!isMock) VeloTextPrimary else VeloTextSecondary
                )
            }
        }

        Box(
            modifier = Modifier
                .weight(1f)
                .clip(RoundedCornerShape(8.dp))
                .background(mockBgColor)
                .border(1.dp, mockBorderColor, RoundedCornerShape(8.dp))
                .clickable { onModeChanged(true) }
                .padding(vertical = 12.dp),
            contentAlignment = Alignment.Center
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Icon(
                    imageVector = Icons.Default.Build,
                    contentDescription = "Simulation",
                    tint = if (isMock) VeloPrimary else VeloTextSecondary,
                    modifier = Modifier.size(16.dp)
                )
                Text(
                    text = "Vorschau (Testmodus)",
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    color = if (isMock) VeloTextPrimary else VeloTextSecondary
                )
            }
        }
    }
}

@Composable
fun StatusWidget(
    status: BLEStatus,
    deviceName: String,
    deviceAddress: String?,
    errorMessage: String?,
    isMock: Boolean,
    hasPermission: Boolean,
    onActionClick: () -> Unit
) {
    val infiniteTransition = rememberInfiniteTransition(label = "PulseInfinite")
    val pulseScale by infiniteTransition.animateFloat(
        initialValue = 1f,
        targetValue = 1.15f,
        animationSpec = infiniteRepeatable(
            animation = tween(1000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "PulseScaleAnim"
    )

    val (statusLabel, statusColor, showPulse, helperText) = when {
        !hasPermission -> Quadruple(
            "Berechtigung fehlt",
            VeloRed,
            false,
            "Bluetooth-Berechtigungen werden benötigt."
        )
        status == BLEStatus.IDLE -> Quadruple(
            "Bereit zum Verbinden",
            VeloTextSecondary,
            false,
            "Tippe auf Verbinden, um nach '$deviceName' zu suchen."
        )
        status == BLEStatus.SCANNING -> Quadruple(
            "Suche läuft...",
            VeloNeonOrange,
            true,
            "Halten Sie das ESP32 im Bluetooth-Bereich des Phones."
        )
        status == BLEStatus.CONNECTED -> Quadruple(
            "Verbunden",
            VeloPrimary,
            false,
            "GATT-Server ready. Services werden ausgelesen..."
        )
        status == BLEStatus.SUBSCRIBED -> Quadruple(
            "Abonniert (Notify aktiv)",
            VeloNeonGreen,
            true,
            "Live Telemetrie-Stream aktiv."
        )
        status == BLEStatus.ERROR -> Quadruple(
            "Verbindungsfehler",
            VeloRed,
            false,
            errorMessage ?: "Unerwarteter Fehler aufgetreten."
        )
        status == BLEStatus.BLUETOOTH_DISABLED -> Quadruple(
            "Bluetooth deaktiviert",
            VeloRed,
            false,
            "Bitte schalten Sie Bluetooth in den Systemeinstellungen ein."
        )
        status == BLEStatus.DISCONNECTED -> Quadruple(
            "Verbindung getrennt",
            VeloTextSecondary,
            false,
            "Die Verbindung wurde beendet."
        )
        else -> Quadruple("Unbekannt", VeloTextSecondary, false, "")
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(28.dp),
        colors = CardDefaults.cardColors(containerColor = VeloSurface),
        border = BorderStroke(1.dp, VeloBorder)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(12.dp)
                            .scale(if (showPulse) pulseScale else 1f)
                            .clip(CircleShape)
                            .background(statusColor)
                    )
                    Column {
                        Text(
                            text = statusLabel,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Bold,
                            color = VeloTextPrimary
                        )
                        if (status == BLEStatus.SUBSCRIBED || status == BLEStatus.CONNECTED) {
                            Text(
                                text = "$deviceName (${deviceAddress ?: "Simulated ID"})",
                                fontSize = 11.sp,
                                color = VeloTextSecondary
                            )
                        } else {
                            Text(
                                text = "Device: $deviceName",
                                fontSize = 11.sp,
                                color = VeloTextSecondary
                            )
                        }
                    }
                }

                Button(
                    onClick = onActionClick,
                    modifier = Modifier.testTag("action_connect_button"),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = if (status == BLEStatus.SCANNING || status == BLEStatus.CONNECTED || status == BLEStatus.SUBSCRIBED) VeloRed else VeloPrimary,
                        contentColor = Color.White
                    ),
                    shape = RoundedCornerShape(20.dp),
                    contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp)
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        val icon = if (status == BLEStatus.SCANNING || status == BLEStatus.CONNECTED || status == BLEStatus.SUBSCRIBED) {
                            Icons.Default.Stop
                        } else if (!hasPermission) {
                            Icons.Default.Security
                        } else {
                            Icons.Default.PlayArrow
                        }
                        
                        Icon(
                            imageVector = icon,
                            contentDescription = "Action button",
                            modifier = Modifier.size(18.dp)
                        )
                        Text(
                            text = if (status == BLEStatus.SCANNING || status == BLEStatus.CONNECTED || status == BLEStatus.SUBSCRIBED) {
                                "Stoppen"
                            } else if (!hasPermission) {
                                "Rechte erteilen"
                            } else {
                                "Verbinden"
                            },
                            fontWeight = FontWeight.Bold,
                            fontSize = 12.sp
                        )
                    }
                }
            }

            // Display dynamic helpful helper text
            Box(
                modifier = Modifier
                    .fillMaximizeWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(Color.White)
                    .border(1.dp, VeloBorder, RoundedCornerShape(12.dp))
                    .padding(8.dp)
            ) {
                Text(
                    text = helperText,
                    fontSize = 11.sp,
                    color = VeloTextSecondary
                )
            }
        }
    }
}

@Composable
fun TelemetryDisplay(
    receivedData: String,
    status: BLEStatus
) {
    // Attempt to parse Sporty structured data (Speed, Cadence, Power)
    val isStructured = receivedData.contains("SPD:") && receivedData.contains("CAD:") && receivedData.contains("PWR:")

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(28.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        border = BorderStroke(1.dp, VeloBorder)
    ) {
        Column(
            modifier = Modifier.padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "CHARACTERISTIC NOTIFY STREAM",
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    color = VeloTextSecondary,
                    letterSpacing = 1.2.sp
                )
                
                val activeLabel = if (status == BLEStatus.SUBSCRIBED) "AKTIV" else "INAKTIV"
                val activeColor = if (status == BLEStatus.SUBSCRIBED) VeloNeonGreen else VeloTextSecondary
                
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(6.dp)
                            .clip(CircleShape)
                            .background(activeColor)
                    )
                    Text(
                        text = activeLabel,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.ExtraBold,
                        color = activeColor
                    )
                }
            }

            if (status != BLEStatus.SUBSCRIBED && receivedData == "No data received yet") {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = 30.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Default.CloudQueue,
                            contentDescription = "Waiting data",
                            tint = VeloTextSecondary.copy(alpha = 0.4f),
                            modifier = Modifier.size(40.dp)
                        )
                        Text(
                            text = "Warte auf Verbindung & Datenstrom...",
                            color = VeloTextSecondary,
                            fontSize = 13.sp,
                            textAlign = TextAlign.Center
                        )
                    }
                }
            } else if (isStructured) {
                // Parse speed, cadence and power
                val parsed = parseSportData(receivedData)
                
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    // Speed Card Cell
                    TelemetryCell(
                        modifier = Modifier.weight(1f),
                        label = "SPEED",
                        value = parsed.speed,
                        unit = "km/h",
                        color = VeloPrimary,
                        icon = Icons.Default.Speed
                    )

                    // Cadence Card Cell
                    TelemetryCell(
                        modifier = Modifier.weight(1f),
                        label = "CADENCE",
                        value = parsed.cadence,
                        unit = "rpm",
                        color = VeloNeonBlue,
                        icon = Icons.AutoMirrored.Filled.DirectionsRun
                    )

                    // Power Card Cell
                    TelemetryCell(
                        modifier = Modifier.weight(1f),
                        label = "POWER",
                        value = parsed.power,
                        unit = "W",
                        color = VeloNeonOrange,
                        icon = Icons.Default.ElectricBolt
                    )
                }
            } else {
                // Fallback for custom or raw strings
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(16.dp))
                        .background(VeloSurface)
                        .border(1.dp, VeloBorder, RoundedCornerShape(16.dp))
                        .padding(20.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = "UUID: 33333333-2222-2222-1111-111100000000",
                            fontSize = 9.sp,
                            fontWeight = FontWeight.Bold,
                            color = VeloTextSecondary,
                            fontFamily = FontFamily.Monospace
                        )
                        Text(
                            text = receivedData,
                            fontSize = 32.sp,
                            fontWeight = FontWeight.Light,
                            color = VeloPrimary,
                            textAlign = TextAlign.Center,
                            modifier = Modifier.testTag("received_data_text")
                        )
                    }
                }
            }
            
            // Bottom Raw Indicator bar
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(VeloSurface)
                    .border(1.dp, VeloBorder, RoundedCornerShape(12.dp))
                    .padding(8.dp)
            ) {
                Text(
                    text = "Daten: $receivedData",
                    fontSize = 11.sp,
                    fontFamily = FontFamily.Monospace,
                    color = VeloTextSecondary,
                    maxLines = 1
                )
            }
        }
    }
}

@Composable
fun TelemetryCell(
    modifier: Modifier = Modifier,
    label: String,
    value: String,
    unit: String,
    color: Color,
    icon: ImageVector
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(16.dp))
            .background(VeloSurface)
            .border(1.dp, VeloBorder, RoundedCornerShape(16.dp))
            .padding(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Icon(
                imageVector = icon,
                contentDescription = label,
                tint = color,
                modifier = Modifier.size(14.dp)
            )
            Text(
                text = label,
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
                color = VeloTextSecondary,
                letterSpacing = 0.5.sp
            )
        }
        Text(
            text = value,
            fontSize = 24.sp,
            fontWeight = FontWeight.Light,
            color = VeloTextPrimary
        )
        Text(
            text = unit,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
            color = color
        )
    }
}

@Composable
fun LogsConsoleView(
    logs: List<String>,
    history: List<String>
) {
    var selectedTab by remember { mutableStateOf(0) } // 0 = BLE Protokolle, 1 = Empfangene Werte

    Column(
        modifier = Modifier
            .fillMaxSize()
            .clip(RoundedCornerShape(16.dp))
            .background(Color(0xFFFEF7FF)) // Light violet background matching theme
            .border(1.dp, VeloBorder, RoundedCornerShape(16.dp))
    ) {
        // Tab selector for console
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(VeloSurface),
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            TabCell(
                modifier = Modifier.weight(1f),
                title = "BLE Terminal Logs",
                isSelected = selectedTab == 0,
                activeColor = VeloPrimary,
                onClick = { selectedTab = 0 }
            )
            TabCell(
                modifier = Modifier.weight(1f),
                title = "Daten-Verlauf",
                isSelected = selectedTab == 1,
                activeColor = VeloNeonGreen,
                onClick = { selectedTab = 1 }
            )
        }

        val scrollState = rememberLazyListState()
        
        if (selectedTab == 0) {
            // Logs tab
            if (logs.isEmpty()) {
                Box(
                    modifier = Modifier.fillMaxSize(),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "Keine Logs vorhanden.",
                        color = VeloTextSecondary,
                        fontFamily = FontFamily.Monospace,
                        fontSize = 11.sp
                    )
                }
            } else {
                // AutoScroll to bottom of logs on state changes
                LaunchedEffect(logs.size) {
                    if (logs.isNotEmpty()) {
                        scrollState.animateScrollToItem(logs.size - 1)
                    }
                }
                
                LazyColumn(
                    state = scrollState,
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(10.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    items(logs) { logMsg ->
                        Text(
                            text = logMsg,
                            color = if (logMsg.contains("Error") || logMsg.contains("failed") || logMsg.contains("Fehler")) VeloRed else if (logMsg.contains("[Test]")) VeloNeonOrange else VeloTextPrimary,
                            fontSize = 11.sp,
                            fontFamily = FontFamily.Monospace,
                            lineHeight = 15.sp
                        )
                    }
                }
            }
        } else {
            // History tab
            if (history.isEmpty()) {
                Box(
                    modifier = Modifier.fillMaxSize(),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "Keine historischen Werte.",
                        color = VeloTextSecondary,
                        fontFamily = FontFamily.Monospace,
                        fontSize = 11.sp
                    )
                }
            } else {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(10.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    items(history) { rawLine ->
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(8.dp))
                                .background(VeloSurface)
                                .border(1.dp, VeloBorder, RoundedCornerShape(8.dp))
                                .padding(8.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = rawLine,
                                color = VeloPrimary,
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun TabCell(
    modifier: Modifier = Modifier,
    title: String,
    isSelected: Boolean,
    activeColor: Color,
    onClick: () -> Unit
) {
    Box(
        modifier = modifier
            .clickable { onClick() }
            .background(if (isSelected) Color(0xFFFEF7FF) else Color.Transparent)
            .drawBehindDivider(if (isSelected) activeColor else Color.Transparent)
            .padding(vertical = 10.dp),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = title,
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            color = if (isSelected) activeColor else VeloTextSecondary
        )
    }
}

// Custom Modifier to draw a beautiful colored underline on the tabs
fun Modifier.drawBehindDivider(color: Color): Modifier = this.drawBehind {
    val strokeWidth = 2.dp.toPx()
    val y = size.height - strokeWidth / 2
    drawLine(
        color = color,
        start = androidx.compose.ui.geometry.Offset(0f, y),
        end = androidx.compose.ui.geometry.Offset(size.width, y),
        strokeWidth = strokeWidth
    )
}

// Custom helper class to store triple attributes
private data class Quadruple<A, B, C, D>(
    val first: A,
    val second: B,
    val third: C,
    val fourth: D
)

// Helper to check standard runtime permissions
private fun checkHasPermissions(context: Context): Boolean {
    return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        ContextCompat.checkSelfPermission(context, Manifest.permission.BLUETOOTH_SCAN) == PackageManager.PERMISSION_GRANTED &&
        ContextCompat.checkSelfPermission(context, Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED
    } else {
        ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
    }
}

// Class to parse telemetric data elements
data class TelemetryState(
    val speed: String,
    val cadence: String,
    val power: String
)

private fun parseSportData(raw: String): TelemetryState {
    try {
        // Sample: "SPD: 24.8 km/h | CAD: 85 rpm | PWR: 180 W"
        val parts = raw.split("|")
        var spdNum = "0.0"
        var cadNum = "0"
        var pwrNum = "0"
        
        for (part in parts) {
            val trimmed = part.trim()
            if (trimmed.startsWith("SPD:")) {
                spdNum = trimmed.substringAfter("SPD:").trim().split(" ")[0]
            } else if (trimmed.startsWith("CAD:")) {
                cadNum = trimmed.substringAfter("CAD:").trim().split(" ")[0]
            } else if (trimmed.startsWith("PWR:")) {
                pwrNum = trimmed.substringAfter("PWR:").trim().split(" ")[0]
            }
        }
        return TelemetryState(spdNum, cadNum, pwrNum)
    } catch (e: Exception) {
        return TelemetryState("0.0", "0", "0")
    }
}

// Extension for full maximize width alignment helper
fun Modifier.fillMaximizeWidth(): Modifier = this.fillMaxWidth()
