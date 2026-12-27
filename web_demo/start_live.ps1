param(
    [string]$CameraUrl = $env:EPR_CAMERA_URL,
    [switch]$TestPhone,
    [string]$LaptopIp
)
$ErrorActionPreference = 'Stop'
$oldPhoneTest = $env:EPR_TEST_PHONE
$oldCameraUrl = $env:EPR_CAMERA_URL
$oldBase = $env:EPR_BASE_URL
$oldLan = $env:EPR_LAN_IP
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($CameraUrl) { $env:EPR_CAMERA_URL = $CameraUrl }
    $env:EPR_LAN_IP = $null
    if ($LaptopIp) {
        $ip = [System.Net.IPAddress]::Parse($LaptopIp)
        if ($ip.ToString() -ne $LaptopIp -or $LaptopIp -notmatch '^(192\.168\.|10\.|172\.(1[6-9]|2[0-9]|3[01])\.)') {
            throw 'Use the private IPv4 address of the laptop Wi-Fi adapter.'
        }
        if (-not [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces().Where({
            $_.GetIPProperties().UnicastAddresses.Address.IPAddressToString -contains $LaptopIp
        })) { throw 'This address is not assigned to the laptop. Check ipconfig.' }
        $env:EPR_BASE_URL = "http://${LaptopIp}:8001"
    }
    $python = 'C:\EPR_MRF_AI\.venv\Scripts\python.exe'
    function Invoke-ProjectPython {
        & $python -B @args
        if ($LASTEXITCODE -ne 0) { throw "Project Python failed (exit $LASTEXITCODE). See output above." }
    }
    Invoke-ProjectPython --version
    Invoke-ProjectPython -m pip install --disable-pip-version-check --only-binary=:all: 'lap>=0.5.12'
    Invoke-ProjectPython web_demo/backend/check_tracking.py
    Invoke-ProjectPython -m unittest -v web_demo.backend.test_inspection web_demo.backend.test_batches
    $env:EPR_TEST_PHONE = '0'
    Invoke-ProjectPython -m unittest -v web_demo.backend.test_live_camera
    if ($TestPhone) {
        Write-Host 'Keep two visible plastic items in the phone view for the tracking test.'
        $env:EPR_TEST_PHONE = '1'
        & $python -B -m unittest -v web_demo.backend.test_live_camera.CameraTests.test_phone
        if ($LASTEXITCODE -ne 0) {
            Write-Warning 'Phone acceptance test FAILED. Starting the server for diagnosis only. Check /camera/status after starting the camera.'
        }
    }
    if ($LaptopIp) {
        $env:EPR_LAN_IP = $LaptopIp
        Write-Host "Read-only QR reports on $env:EPR_BASE_URL. Use a trusted private network."
    }
    Write-Host 'Open http://127.0.0.1:8000/app/ and select Start camera. Press Ctrl+C here to exit.'
    Invoke-ProjectPython -m uvicorn web_demo.backend.main:app --host 127.0.0.1 --port 8000 --workers 1
} finally {
    $env:EPR_TEST_PHONE = $oldPhoneTest
    $env:EPR_CAMERA_URL = $oldCameraUrl
    $env:EPR_BASE_URL = $oldBase
    $env:EPR_LAN_IP = $oldLan
    Pop-Location
}
