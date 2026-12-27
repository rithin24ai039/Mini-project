# Production batches and QR reports

Start in PowerShell at the original project root. Stop an older server with Ctrl+C before restarting.

```powershell
Set-Location C:\EPR_MRF_AI
.\web_demo\start_live.ps1
```

Open http://127.0.0.1:8000/app/ on the laptop. The launcher runs the real model compatibility check, isolated SQLite and batch tests, and camera replay tests before opening the server. Add `-TestPhone` to run the separate two-object phone-camera check. A failed phone check is reported and permits diagnostic startup. Other test failures stop startup.

## Scanning from a phone

1. Connect the laptop and scanning phone to the same trusted Wi-Fi. Run `ipconfig` on the laptop and find the IPv4 address under its active Wi-Fi adapter. The IP Webcam address belongs to the phone. It is a different setting.
2. Replace the example laptop address in this command with that IPv4 address.

```powershell
.\web_demo\start_live.ps1 -LaptopIp 192.168.1.20
```

3. Keep the server running. Use the laptop's local operator page on port 8000. Labels now link to the laptop on port 8001. If Windows Firewall asks, allow the report service only for a trusted private network. Avoid public networks and router port forwarding.
4. Scan a completed batch label with a phone camera. If the phone is busy running IP Webcam, use another device or stop capture first. A scan only reads the report. Anyone with the link and network access can see operator IDs and inspection history. Use station IDs instead of personal information.
5. If the laptop address changes or a label was made in laptop-only mode, open the batch from the laptop and use **Update label for current server address**. Reprint the QR label. Existing labels retain their original destination until updated. Reissuing is logged. A stable private address avoids reprinting.

For a separately managed service, `EPR_BASE_URL` accepts an HTTP or HTTPS origin with an optional port. It controls generated links only. It does not start a listener. The launcher overrides it when `-LaptopIp` is supplied. The default is http://127.0.0.1:8000, usable only on this laptop.

## Operating procedure

- Start the camera and review the recorded objects. Reject duplicate tracks or false detections. A physical item can acquire a new ID after leaving view or restarting capture.
- Enter an operator ID. Verify the category or correct it before sorting. Enter the bin ID when available and confirm only after physical placement. A finalized segregation cannot be edited in place.
- All-time counts include uploads. Both camera and upload records enter production after verification and physical placement. Reject duplicate photos. Each category carries forward its unassigned records. Multiple bins for one category are listed on the report.
- The 25th eligible item creates the batch, 25 links, QR image and audit events in one transaction. If the operation fails, refresh records before retrying. A repeated confirmation cannot reuse an item.
- Expand **Completed batches** on the existing page. Open a report to print its label or download a QR PNG or JSON report. Use **Refresh records** to see changes from another tab.
- Record a measured net weight in kg, or gross and tare together. Up to three decimal places are supported. The first weight advances CREATED to WEIGHED. Later measurements keep prior values and do not reset the status. Confirm STORED, SEALED and DISPATCHED separately. Use the reference field for location, seal or handover information. Dispatched batches are closed.
- Scanning retrieves a record. Inspect the physical container separately. Local SQLite history and operator-entered IDs do not provide independent authentication or tamper-proof storage.

## Storage and tests

The first application startup extends `web_demo/backend/inspections.sqlite3` in place and groups any previously eligible records. The original inspection session field remains unchanged. No model training is involved. The pre-change snapshot in `web_demo/pre_batches.zip` contains the original database and the edited source files. Keep it private. Restoring the old database would discard newer records.

Run the isolated batch tests without starting a camera or loading YOLO.

```powershell
& "C:\EPR_MRF_AI\.venv\Scripts\python.exe" -B -m unittest -v web_demo.backend.test_batches
```

The local API exposes GET /batches, /batches/progress, /batches/{id}, /batches/{id}/history, /batches/{id}/qr and /batches/{id}/download. Request HTML for the browser report or JSON for data. Local POST operations under /batches/{id} are /weight, /status and /qr for label reissue. The optional phone server has only individual report, script, QR and download routes.
