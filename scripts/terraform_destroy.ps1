param(
    [Parameter(Mandatory = $true)]
    [string]$BucketName,
    [Parameter(Mandatory = $true)]
    [string]$StateBucket,
    [string]$Region = "us-east-1"
)

$environmentDirectory = Join-Path $PSScriptRoot "..\infrastructure\terraform\environments\dev"
$resolvedDirectory = (Resolve-Path $environmentDirectory).Path
$confirmation = Read-Host "This deletes the DataGate dev RDS database and all S3 object versions. Type datagate-dev to continue"
if ($confirmation -cne "datagate-dev") {
    Write-Error "Teardown cancelled."
    exit 1
}

terraform -chdir=$resolvedDirectory init `
    -backend-config="bucket=$StateBucket" `
    -backend-config="key=datagate/dev/terraform.tfstate" `
    -backend-config="region=$Region" `
    -backend-config="use_lockfile=true"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

terraform -chdir=$resolvedDirectory destroy `
    -var="bucket_name=$BucketName" `
    -var="force_bucket_destroy=true" `
    -auto-approve
exit $LASTEXITCODE
