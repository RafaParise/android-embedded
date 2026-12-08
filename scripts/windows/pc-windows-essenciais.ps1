# pc-windows-essenciais.ps1 - o lado WINDOWS do pedido de 07/12/2026 (PEDIDOS-07-12 P14): utilitarios livres, RGB e drivers
# da TUF GAMING B550M-PLUS. Roda no Windows do dual boot (o Claude nao alcanca o Windows ligado: e o Rafael quem roda).
#   powershell -ExecutionPolicy Bypass -File pc-windows-essenciais.ps1            mostra o que falta e instala o que e livre
#   powershell -ExecutionPolicy Bypass -File pc-windows-essenciais.ps1 -SoVer     so mostra (nao instala nada)
# O que faz:
#   - 7-Zip (livre) no lugar do WinRAR (o WinRAR e pago depois de 40 dias de avaliacao)
#   - OpenRGB (livre): o mesmo RGB do Linux (placa Aura e memorias ENE), com os mesmos perfis (univo, jogo, noite)
#   - mostra a BIOS atual (no Linux: 3621) e abre a pagina de Suporte da placa para os drivers oficiais (chipset AMD,
#     rede Realtek, audio Realtek), sem adivinhar versao; o Windows Update tambem instala parte deles sozinho
# Armoury Crate e Aura Creator NAO sao instalados aqui: brigam com o OpenRGB pelo controle das luzes e o Armoury Crate teve
# falha grave de seguranca no driver em 2025 [Provavel: CVE-2025-3464]. Se o Rafael quiser mesmo assim, e pela pagina da ASUS.
# Desfazer: winget uninstall 7zip.7zip / winget uninstall OpenRGB.OpenRGB (o PawnIO: winget uninstall namazso.PawnIO)
# 07/12/2026: rodado pelo Claude no Windows portatil (VM, SSH): o winget NAO abre numa sessao SSH ("Nao e possivel iniciar o
# aplicativo"); la o OpenRGB 1.1 e o PawnIO 2.2 entraram pelos instaladores oficiais (URL e SHA-256 do manifesto do
# winget-pkgs, conferidos), msiexec /qn e PawnIO_setup -install -silent. O ID antigo (CalcProgrammer1.OpenRGB) nao existe.
# Na VM a lista "sem driver" mostra pecas virtuais (Virtual Display Driver, AMD Crash Defender): so vale no PC de verdade.
param([switch]$SoVer)
$ErrorActionPreference = 'Continue'
$bios = (Get-CimInstance Win32_BIOS).SMBIOSBIOSVersion
$placa = (Get-CimInstance Win32_BaseBoard).Product
Write-Output "Placa: $placa | BIOS: $bios (no Linux de 07/12 era 3621)"
$apps = @(
    @{ Id = '7zip.7zip'; Nome = '7-Zip (no lugar do WinRAR)' },
    @{ Id = 'OpenRGB.OpenRGB'; Nome = 'OpenRGB (RGB da placa e das memorias; traz o PawnIO para ler as memorias)' }
)
foreach ($a in $apps) {
    $tem = winget list --id $a.Id -e --accept-source-agreements 2>$null | Select-String -SimpleMatch $a.Id
    if ($tem) { Write-Output "[ok] ja instalado: $($a.Nome)" }
    elseif ($SoVer) { Write-Output "[--] falta: $($a.Nome)" }
    else {
        Write-Output "instalando: $($a.Nome)"
        winget install --id $a.Id -e --silent --accept-package-agreements --accept-source-agreements
    }
}
# drivers: os que o Windows enxerga sem driver (aparecem com erro no Gerenciador de Dispositivos)
$sem = Get-CimInstance Win32_PnPEntity | Where-Object { $_.ConfigManagerErrorCode -ne 0 } | Select-Object -ExpandProperty Name
if ($sem) { Write-Output "Dispositivos sem driver:"; $sem | ForEach-Object { Write-Output "  - $_" } } else { Write-Output "[ok] nenhum dispositivo sem driver" }
if (-not $SoVer) {
    Start-Process 'https://www.asus.com/motherboards-components/motherboards/tuf-gaming/tuf-gaming-b550m-plus/helpdesk_download/'
    Write-Output "Abri a pagina de drivers da placa: baixe Chipset (AMD), LAN (Realtek) e Audio (Realtek) se o Windows Update nao trouxe."
}
