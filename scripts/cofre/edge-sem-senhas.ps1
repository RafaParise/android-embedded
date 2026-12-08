# edge-sem-senhas.ps1 - desliga o "salvar senhas" do Microsoft Edge no Windows e instala a extensao oficial do Bitwarden
# (07/12/2026, pedido do Rafael: o cofre de senhas e o Vaultwarden do A12, ver memoria/COFRE-SENHAS.md).
# Politicas do USUARIO (HKCU): nao precisa de administrador; o Edge obedece ao reabrir (confira em edge://policy).
# NAO apaga as senhas que o Edge ja guardou: so esconde e para de oferecer. Exporte antes, se quiser levar ao cofre.
#   powershell -ExecutionPolicy Bypass -File edge-sem-senhas.ps1            aplica
#   powershell -ExecutionPolicy Bypass -File edge-sem-senhas.ps1 -Desfazer  volta como era
#   ... -Maquina (como administrador)  o mesmo em HKLM, para TODAS as contas do Windows (07/12/2026: no Windows portatil
#   duas das quatro politicas do HKCU sumiram entre duas sessoes SSH, causa nao achada; em HKLM ficaram). -Maquina -Desfazer volta.
param([switch]$Desfazer, [switch]$Maquina)
$ErrorActionPreference = 'Stop'
$base = if ($Maquina) { 'HKLM:\SOFTWARE\Policies\Microsoft\Edge' } else { 'HKCU:\Software\Policies\Microsoft\Edge' }
$lista = Join-Path $base 'ExtensionInstallForcelist'
$bitwarden = 'jbkfoedolllekgbhcbcoahefnbanhhlh;https://edge.microsoft.com/extensionwebstorebase/v1/crx'

if ($Desfazer) {
    foreach ($n in 'PasswordManagerEnabled', 'PasswordMonitorAllowed', 'AutofillCreditCardEnabled') {
        Remove-ItemProperty -Path $base -Name $n -ErrorAction SilentlyContinue
    }
    if (Test-Path $lista) {
        $p = Get-ItemProperty $lista
        foreach ($nome in ($p.PSObject.Properties | Where-Object { $_.Value -eq $bitwarden }).Name) {
            Remove-ItemProperty -Path $lista -Name $nome
        }
    }
    Write-Output 'Desfeito: o Edge volta a oferecer salvar senhas ao reabrir (a extensao Bitwarden deixa de ser obrigatoria).'
    exit 0
}

# 07/12/2026: SO cria se faltar. `New-Item -Force` numa chave do registro que ja existe a RECRIA vazia (testado no Windows
# portatil): apagaria as outras politicas do Edge (o HKLM do portatil tem ~30 da faxina) e outras extensoes obrigatorias.
if (-not (Test-Path $base)) { New-Item -Path $base -Force | Out-Null }
New-ItemProperty -Path $base -Name 'PasswordManagerEnabled' -Value 0 -PropertyType DWord -Force | Out-Null
New-ItemProperty -Path $base -Name 'PasswordMonitorAllowed' -Value 0 -PropertyType DWord -Force | Out-Null
New-ItemProperty -Path $base -Name 'AutofillCreditCardEnabled' -Value 0 -PropertyType DWord -Force | Out-Null
if (-not (Test-Path $lista)) { New-Item -Path $lista -Force | Out-Null }
$p = Get-ItemProperty $lista
$ja = $p.PSObject.Properties | Where-Object { $_.Value -eq $bitwarden }
if (-not $ja) {
    $n = 1
    while ($p.PSObject.Properties.Name -contains "$n") { $n++ }
    New-ItemProperty -Path $lista -Name "$n" -Value $bitwarden -PropertyType String -Force | Out-Null
}
Write-Output 'Pronto: feche e reabra o Edge. Em edge://policy deve aparecer PasswordManagerEnabled = false.'
Write-Output 'Na extensao Bitwarden: Auto-hospedado > o endereco do cofre (no celular: cofre endereco).'
