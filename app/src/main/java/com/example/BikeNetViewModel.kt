package com.example

import android.annotation.SuppressLint
import android.app.Application
import android.bluetooth.*
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.*

enum class BLEStatus {
    IDLE,
    PERMISSIONS_NOT_GRANTED,
    BLUETOOTH_DISABLED,
    SCANNING,
    CONNECTED,
    SUBSCRIBED,
    ERROR,
    DISCONNECTED
}

data class BikeNetState(
    val status: BLEStatus = BLEStatus.IDLE,
    val deviceName: String? = null,
    val deviceAddress: String? = null,
    val receivedData: String = "No data received yet",
    val history: List<String> = emptyList(),
    val logs: List<String> = emptyList(),
    val errorMessage: String? = null,
    val isMockMode: Boolean = false
)

@SuppressLint("MissingPermission")
class BikeNetViewModel(application: Application) : AndroidViewModel(application) {

    private val _uiState = MutableStateFlow(BikeNetState())
    val uiState = _uiState.asStateFlow()

    private val bluetoothManager = application.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager
    private val bluetoothAdapter = bluetoothManager?.adapter

    private var bluetoothGatt: BluetoothGatt? = null
    private var isScanning = false
    private var mockJob: Job? = null

    companion object {
        private const val TAG = "BikeNetViewModel"
        // Target settings
        private const val TARGET_DEVICE_NAME = "BikeNET_ESP32"
        private val TARGET_CHARACTERISTIC_UUID = UUID.fromString("33333333-2222-2222-1111-111100000000")
        private val CCCD_UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
    }

    private val scanCallback = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, result: ScanResult?) {
            result?.let {
                val deviceName = it.scanRecord?.deviceName ?: it.device.name
                if (deviceName == TARGET_DEVICE_NAME) {
                    addLog("Found target device: $TARGET_DEVICE_NAME - Address: ${it.device.address}")
                    stopScanReal()
                    connectToDevice(it.device)
                }
            }
        }

        override fun onScanFailed(errorCode: Int) {
            super.onScanFailed(errorCode)
            val errorMsg = when (errorCode) {
                SCAN_FAILED_ALREADY_STARTED -> "Scan already started"
                SCAN_FAILED_APPLICATION_REGISTRATION_FAILED -> "App registration failed"
                SCAN_FAILED_INTERNAL_ERROR -> "Internal scanner error"
                SCAN_FAILED_FEATURE_UNSUPPORTED -> "BLE Scan unsupported"
                else -> "Unknown error code: $errorCode"
            }
            addLog("Scan failed: $errorMsg")
            _uiState.update { it.copy(status = BLEStatus.ERROR, errorMessage = "Scan failed: $errorMsg") }
            isScanning = false
        }
    }

    private val gattCallback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(gatt: BluetoothGatt, status: Int, newState: Int) {
            if (status != BluetoothGatt.GATT_SUCCESS) {
                addLog("GATT error state: $status, disconnecting...")
                disconnectAndCleanup("GATT Connection error: state $status")
                return
            }

            if (newState == BluetoothProfile.STATE_CONNECTED) {
                addLog("Connected to ${gatt.device.name ?: "Unknown Device"}. Discovering services...")
                _uiState.update { 
                    it.copy(
                        status = BLEStatus.CONNECTED,
                        deviceName = gatt.device.name ?: TARGET_DEVICE_NAME,
                        deviceAddress = gatt.device.address
                    )
                }
                gatt.discoverServices()
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                addLog("Disconnected from remote device.")
                disconnectAndCleanup("Connection closed by remote device.")
            }
        }

        override fun onServicesDiscovered(gatt: BluetoothGatt, status: Int) {
            if (status != BluetoothGatt.GATT_SUCCESS) {
                addLog("Service discovery failed with status $status")
                return
            }

            addLog("Services discovered successfully. Scanning for custom characteristic...")
            var targetChar: BluetoothGattCharacteristic? = null

            for (service in gatt.services) {
                for (char in service.characteristics) {
                    if (char.uuid == TARGET_CHARACTERISTIC_UUID) {
                        targetChar = char
                        break
                    }
                }
                if (targetChar != null) break
            }

            if (targetChar != null) {
                addLog("Found matching Characteristic: ${targetChar.uuid}")
                subscribeToNotifications(gatt, targetChar)
            } else {
                addLog("Characteristic $TARGET_CHARACTERISTIC_UUID not found on device!")
                _uiState.update { it.copy(status = BLEStatus.ERROR, errorMessage = "Required characteristic not found") }
            }
        }

        @Deprecated("Deprecated in Java", ReplaceWith("onCharacteristicChanged(gatt, characteristic, characteristic.value)"))
        override fun onCharacteristicChanged(gatt: BluetoothGatt, characteristic: BluetoothGattCharacteristic) {
            val dataValue = characteristic.value ?: byteArrayOf()
            handleReceivedBytes(dataValue)
        }

        override fun onCharacteristicChanged(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
            value: ByteArray
        ) {
            handleReceivedBytes(value)
        }

        override fun onDescriptorWrite(gatt: BluetoothGatt, descriptor: BluetoothGattDescriptor, status: Int) {
            if (status == BluetoothGatt.GATT_SUCCESS) {
                addLog("Subscribed successfully to notifications.")
                _uiState.update { it.copy(status = BLEStatus.SUBSCRIBED) }
            } else {
                addLog("Subscription descriptor write failed with status: $status")
            }
        }
    }

    private fun handleReceivedBytes(value: ByteArray) {
        val stringVal = String(value, Charsets.UTF_8).trim()
        val currentTime = Calendar.getInstance().let {
            String.format("%02d:%02d:%02d", it.get(Calendar.HOUR_OF_DAY), it.get(Calendar.MINUTE), it.get(Calendar.SECOND))
        }
        val formattedMsg = "[$currentTime] $stringVal"
        
        viewModelScope.launch {
            _uiState.update { state ->
                val newHistory = (listOf(formattedMsg) + state.history).take(100)
                state.copy(
                    receivedData = stringVal,
                    history = newHistory
                )
            }
        }
    }

    fun startConnectionProcess() {
        if (_uiState.value.isMockMode) {
            startMockConnection()
            return
        }

        if (bluetoothAdapter == null) {
            _uiState.update { it.copy(status = BLEStatus.ERROR, errorMessage = "Bluetooth not supported on this device") }
            return
        }

        if (!bluetoothAdapter.isEnabled) {
            _uiState.update { it.copy(status = BLEStatus.BLUETOOTH_DISABLED, errorMessage = "Bluetooth is disabled. Please enable Bluetooth.") }
            return
        }

        startScanning()
    }

    private fun startScanning() {
        val scanner = bluetoothAdapter?.bluetoothLeScanner
        if (scanner == null) {
            addLog("Error: LE Scanner not available. Is Bluetooth enabled?")
            _uiState.update { it.copy(status = BLEStatus.ERROR, errorMessage = "Bluetooth LE Scanner was not found") }
            return
        }

        addLog("Starting BLE scanning for device named '$TARGET_DEVICE_NAME'...")
        _uiState.update { 
            it.copy(
                status = BLEStatus.SCANNING,
                errorMessage = null,
                deviceName = null,
                deviceAddress = null
            ) 
        }

        val settings = ScanSettings.Builder()
            .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
            .build()

        isScanning = true
        scanner.startScan(null, settings, scanCallback)

        // Stop scanning automatically after 30 seconds to save battery
        Handler(Looper.getMainLooper()).postDelayed({
            if (isScanning) {
                addLog("Scan timeout. No device found.")
                stopScanReal()
                if (_uiState.value.status == BLEStatus.SCANNING) {
                    _uiState.update { it.copy(status = BLEStatus.ERROR, errorMessage = "Scan timeout: '$TARGET_DEVICE_NAME' not found.") }
                }
            }
        }, 30000)
    }

    private fun stopScanReal() {
        if (isScanning) {
            addLog("Stopping scan.")
            try {
                bluetoothAdapter?.bluetoothLeScanner?.stopScan(scanCallback)
            } catch (e: Exception) {
                Log.e(TAG, "Error stopping scan", e)
            }
            isScanning = false
        }
    }

    private fun connectToDevice(device: BluetoothDevice) {
        addLog("Connecting to Gatt server on ${device.address}...")
        bluetoothGatt = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            device.connectGatt(getApplication(), false, gattCallback, BluetoothDevice.TRANSPORT_LE)
        } else {
            device.connectGatt(getApplication(), false, gattCallback)
        }
    }

    private fun subscribeToNotifications(gatt: BluetoothGatt, char: BluetoothGattCharacteristic) {
        addLog("Enabling local notifications for characteristic...")
        gatt.setCharacteristicNotification(char, true)

        val descriptor = char.getDescriptor(CCCD_UUID)
        if (descriptor != null) {
            addLog("Writing CCCD descriptor to enable remote notifications...")
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                gatt.writeDescriptor(descriptor, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)
            } else {
                @Suppress("DEPRECATION")
                descriptor.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
                @Suppress("DEPRECATION")
                gatt.writeDescriptor(descriptor)
            }
        } else {
            addLog("Error: Notification Descriptor (CCCD) not found on Characteristic!")
            _uiState.update { it.copy(status = BLEStatus.ERROR, errorMessage = "Notification descriptor not found on device") }
        }
    }

    fun disconnect() {
        if (_uiState.value.isMockMode) {
            stopMockConnection()
            return
        }
        stopScanReal()
        disconnectAndCleanup("Disconnected by user request.")
    }

    private fun disconnectAndCleanup(completionMessage: String) {
        stopScanReal()
        bluetoothGatt?.let { gatt ->
            try {
                gatt.disconnect()
                gatt.close()
            } catch (e: Exception) {
                Log.e(TAG, "Exception during GATT closure", e)
            }
        }
        bluetoothGatt = null
        addLog(completionMessage)
        _uiState.update { 
            it.copy(
                status = BLEStatus.IDLE, 
                deviceName = null, 
                deviceAddress = null
            ) 
        }
    }

    fun toggleMockMode(enabled: Boolean) {
        disconnect()
        _uiState.update { 
            it.copy(
                isMockMode = enabled,
                logs = emptyList(),
                history = emptyList(),
                receivedData = "No data received yet"
            ) 
        }
        addLog("Switched to ${if (enabled) "TEST PREVIEW" else "REAL BLE"} Mode.")
    }

    private fun startMockConnection() {
        mockJob?.cancel()
        _uiState.update { 
            it.copy(
                status = BLEStatus.SCANNING,
                deviceName = null,
                deviceAddress = null,
                errorMessage = null
            ) 
        }
        addLog("[Test] Scanning for simulated '$TARGET_DEVICE_NAME'...")
        
        mockJob = viewModelScope.launch(Dispatchers.Default) {
            delay(1500)
            addLog("[Test] Found target device: $TARGET_DEVICE_NAME - Address: AA:BB:CC:DD:EE:FF")
            addLog("[Test] Connecting to local mock Gatt...")
            _uiState.update { 
                it.copy(
                    status = BLEStatus.CONNECTED,
                    deviceName = TARGET_DEVICE_NAME,
                    deviceAddress = "AA:BB:CC:DD:EE:FF"
                ) 
            }
            delay(1500)
            addLog("[Test] Mock Service discovery successful. Subscribing to $TARGET_CHARACTERISTIC_UUID...")
            _uiState.update { it.copy(status = BLEStatus.SUBSCRIBED) }
            
            var counter = 0
            while (true) {
                delay(1200)
                counter++
                val speed = (20.0 + (Math.sin(counter * 0.1) * 5.0) + (Math.random() * 0.5))
                val cadence = (75 + (counter % 12) + (Math.random() * 2)).toInt()
                val power = (150 + (counter % 40) + (Math.random() * 10)).toInt()
                
                // Simulated sporty telemetrics string emitted by the ESP32 Bike computer
                val telemetrySample = String.format(
                    Locale.US,
                    "SPD: %.1f km/h | CAD: %d rpm | PWR: %d W",
                    speed, cadence, power
                )
                
                handleReceivedBytes(telemetrySample.toByteArray(Charsets.UTF_8))
            }
        }
    }

    private fun stopMockConnection() {
        mockJob?.cancel()
        mockJob = null
        addLog("[Test] Mock Connection terminated.")
        _uiState.update { 
            it.copy(
                status = BLEStatus.IDLE,
                deviceName = null,
                deviceAddress = null
            ) 
        }
    }

    fun addLog(msg: String) {
        val currentTime = Calendar.getInstance().let {
            String.format("%02d:%02d:%02d", it.get(Calendar.HOUR_OF_DAY), it.get(Calendar.MINUTE), it.get(Calendar.SECOND))
        }
        viewModelScope.launch(Dispatchers.Main) {
            _uiState.update { state ->
                state.copy(logs = state.logs + "[$currentTime] $msg")
            }
        }
    }

    override fun onCleared() {
        super.onCleared()
        disconnect()
        mockJob?.cancel()
    }
}
