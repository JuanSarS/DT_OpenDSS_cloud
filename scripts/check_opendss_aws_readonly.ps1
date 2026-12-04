param([string]$Profile='opendss-deployer',[string]$Region='us-east-2',[string]$Stack='opendss-thesis-main',[string]$Output='data/runtime/cloud_validation/aws_readonly.json')
$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
& .venv/Scripts/python.exe -m scripts.check_opendss_aws_readonly --profile $Profile --region $Region --stack $Stack --output $Output
if ($LASTEXITCODE -ne 0) { throw 'Read-only check failed' }
