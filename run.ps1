# One-command start (Windows PowerShell). Usage:  .\run.ps1            (polar library, default data\)
#                                                  .\run.ps1 -Library policy
param([string]$Library = "polar")
if ($Library -eq "policy") { $env:SOP_DATA_DIR = "data_policy"; $env:SOP_LIBRARY_NAME = "Policy Library" }
Write-Host "Library: $Library  (data dir: $($env:SOP_DATA_DIR))"
Start-Process powershell -ArgumentList "-NoExit","-Command","python -m uvicorn backend_api.main:app --port 8000"
Start-Process powershell -ArgumentList "-NoExit","-Command","cd frontend; python -m http.server 5500"
Start-Sleep 3; Start-Process "http://localhost:5500"
Write-Host "Ollama must be running (ollama serve). Add documents with: python -m src.build_library <folder>"
