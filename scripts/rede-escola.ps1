# rede-escola.ps1 - leitura da PROPRIA conexao com o Wi-Fi da escola (25/11/2026, pedido do Rafael).
# Cenario: o PC tem a internet dos dados moveis do celular pelo USB tethering E esta no Wi-Fi da escola ao mesmo tempo.
# O script testa SO a conexao desta maquina (e, com -Celular, a do A12 pelo cabo): endereco, gateway, DNS, portal de login,
# o que passa e o que nao passa pelo Wi-Fi da escola, e por que o Android marca "!".
# NAO faz: varredura da rede, escaneamento de outros aparelhos, captura de trafego, acesso ao roteador/FortiGate. A rede e da SEDUC.
#
#   pwsh -File rede-escola.ps1                 leitura do PC (relatorio em docs\rede-escola\AAAA-MM-DD-HHMM.md)
#   pwsh -File rede-escola.ps1 -Celular        tambem le o A12 pelo cabo USB (rode quando o "!" aparecer)
#   pwsh -File rede-escola.ps1 -Prioridade     (como administrador) internet pelo USB, Wi-Fi da escola so para o teste
#   pwsh -File rede-escola.ps1 -Desfazer       (como administrador) volta as metricas como estavam
param([switch]$Celular, [switch]$Prioridade, [switch]$Desfazer)
$ErrorActionPreference = 'Continue'
$raiz = Split-Path -Parent $PSScriptRoot
$pasta = Join-Path $raiz 'docs\rede-escola'
New-Item -ItemType Directory -Force $pasta | Out-Null
$salvo = Join-Path $pasta 'metricas-antes.json'
$curl = (Get-Command curl.exe -ErrorAction SilentlyContinue).Source

function Interfaces {
  $wifi = Get-NetAdapter -Physical -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Up' -and ($_.MediaType -match '802.11' -or $_.Name -match 'Wi-?Fi|Wireless') } | Select-Object -First 1
  $usb = Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Up' -and $_.InterfaceDescription -match 'RNDIS|Remote NDIS|NCM|Samsung|Android' } | Select-Object -First 1
  [pscustomobject]@{ Wifi = $wifi; Usb = $usb }
}

if ($Prioridade -or $Desfazer) {
  $adm = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
  if (-not $adm) { Write-Host 'Precisa do PowerShell como administrador.'; exit 1 }
  if ($Desfazer) {
    if (-not (Test-Path $salvo)) { Write-Host 'Nada para desfazer (nao achei metricas-antes.json).'; exit 0 }
    foreach ($m in (Get-Content $salvo -Raw | ConvertFrom-Json)) {
      if ($m.Automatica) { Set-NetIPInterface -InterfaceIndex $m.Indice -AutomaticMetric Enabled -ErrorAction SilentlyContinue }
      else { Set-NetIPInterface -InterfaceIndex $m.Indice -InterfaceMetric $m.Metrica -ErrorAction SilentlyContinue }
    }
    Remove-Item $salvo; Write-Host 'Metricas de volta como estavam.'; exit 0
  }
  $i = Interfaces
  if (-not $i.Wifi -or -not $i.Usb) { Write-Host 'Preciso do Wi-Fi E do USB tethering ligados.'; exit 1 }
  $antes = foreach ($a in @($i.Wifi, $i.Usb)) {
    $ip = Get-NetIPInterface -InterfaceIndex $a.ifIndex -AddressFamily IPv4
    [pscustomobject]@{ Indice = $a.ifIndex; Metrica = $ip.InterfaceMetric; Automatica = ($ip.AutomaticMetric -eq 'Enabled') }
  }
  if (-not (Test-Path $salvo)) { $antes | ConvertTo-Json | Set-Content $salvo }
  Set-NetIPInterface -InterfaceIndex $i.Usb.ifIndex -InterfaceMetric 5
  Set-NetIPInterface -InterfaceIndex $i.Wifi.ifIndex -InterfaceMetric 500
  Write-Host "Internet pelo USB ($($i.Usb.Name)); Wi-Fi ($($i.Wifi.Name)) so para o teste. Para voltar: -Desfazer"
  exit 0
}

$r = [System.Collections.Generic.List[string]]::new()
function L([string]$t) { $r.Add($t); Write-Host $t }
L "# Rede da escola - $(Get-Date -Format 'dd/MM/yyyy HH:mm')"
L ''
L 'So a conexao desta maquina (e do A12 com -Celular). Nada de varredura nem trafego de outros.'
L ''
$i = Interfaces
L '## Interfaces'
foreach ($par in @(@('Wi-Fi', $i.Wifi), @('USB (dados do celular)', $i.Usb))) {
  $nome, $a = $par
  if (-not $a) { L "- ${nome}: NAO conectado"; continue }
  $c = Get-NetIPConfiguration -InterfaceIndex $a.ifIndex
  $m = (Get-NetIPInterface -InterfaceIndex $a.ifIndex -AddressFamily IPv4).InterfaceMetric
  $ssid = ''
  if ($nome -eq 'Wi-Fi') { $ssid = ((netsh wlan show interfaces) -match '^\s+SSID\s+:' | Select-Object -First 1) -replace '^\s+SSID\s+:\s*', '' }
  $v6 = @($c.IPv6Address | Where-Object { $_.PrefixOrigin -ne 'WellKnown' -and $_.IPAddress -notmatch '^fe80' }).Count
  $gw = @($c.IPv4DefaultGateway | ForEach-Object { $_.NextHop }) -join ','
  $dns = @($c.DNSServer | Where-Object AddressFamily -eq 2 | ForEach-Object { $_.ServerAddresses } | Select-Object -Unique) -join ','
  $ip4 = @($c.IPv4Address | ForEach-Object { "$($_.IPAddress)/$($_.PrefixLength)" }) -join ','
  $extra = if ($ssid) { " ssid=$ssid" } else { '' }
  L "- ${nome}: $($a.Name) ip=$ip4 gateway=$gw dns=$dns metrica=$m ipv6_global=$v6$extra"
  if ($nome -eq 'Wi-Fi') {
    # o enlace desta maquina com o ponto de acesso (sem o BSSID): autenticacao, faixa, canal, sinal e velocidade
    $w = netsh wlan show interfaces
    $campos = 'Authentication|Autentica', 'Cipher|Codifica', 'Band|Banda', 'Channel|Canal', 'Signal|Sinal', 'Receive rate|Taxa de recep', 'Transmit rate|Taxa de transm', 'Radio type|Tipo de r'
    $lin = foreach ($cpo in $campos) { ($w | Where-Object { $_ -match "^\s+($cpo)" } | Select-Object -First 1) -replace '^\s+', '' -replace '\s{2,}', ' ' }
    $txt = ($lin | Where-Object { $_ }) -join ' | '
    L "    enlace: $(if ($txt) { $txt } else { '(o Windows nao mostrou: o netsh pede a Localizacao do Windows ligada)' })"
    $dh = Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1
    $suf = (Get-DnsClient -InterfaceIndex $a.ifIndex -ErrorAction SilentlyContinue).ConnectionSpecificSuffix
    L "    endereco: origem=$($dh.PrefixOrigin) validade=$($dh.ValidLifetime) sufixo_dns=$suf"
  }
}
$padrao = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | Sort-Object { $_.RouteMetric + (Get-NetIPInterface -InterfaceIndex $_.ifIndex -AddressFamily IPv4).InterfaceMetric } | Select-Object -First 1
L "- Internet desta maquina sai por: $((Get-NetAdapter -InterfaceIndex $padrao.ifIndex -ErrorAction SilentlyContinue).Name)"
L ''

# Uma requisicao presa ao IP do Wi-Fi (o curl do Windows nao consegue com duas redes juntas): resolve pelo DNS da escola,
# conecta, faz o TLS e le SO a primeira linha e o Location da resposta. Devolve "codigo tempo [-> host]" ou a etapa que falhou.
function Testa-Url([string]$url, [string]$ipLocal, [string]$dnsServ) {
  $u = [Uri]$url
  $t0 = [Diagnostics.Stopwatch]::StartNew()
  $res = Resolve-DnsName $u.Host -Server $dnsServ -Type A -DnsOnly -QuickTimeout -ErrorAction SilentlyContinue | Where-Object Type -eq 'A' | Select-Object -First 1
  if (-not $res) { return 'DNS da escola nao respondeu' }
  $s = [System.Net.Sockets.Socket]::new([System.Net.Sockets.AddressFamily]::InterNetwork, [System.Net.Sockets.SocketType]::Stream, [System.Net.Sockets.ProtocolType]::Tcp)
  try {
    $s.Bind([System.Net.IPEndPoint]::new([System.Net.IPAddress]::Parse($ipLocal), 0))
    if (-not ($s.ConnectAsync([System.Net.IPAddress]::Parse($res.IPAddress), $u.Port).Wait(8000) -and $s.Connected)) { return "sem conexao ($($res.IPAddress):$($u.Port))" }
    $st = [System.Net.Sockets.NetworkStream]::new($s, $true)
    $st.ReadTimeout = 8000; $st.WriteTimeout = 8000
    if ($u.Scheme -eq 'https') {
      $tls = [System.Net.Security.SslStream]::new($st, $false)
      try { $tls.AuthenticateAsClient($u.Host) } catch { return "TLS recusado ou trocado (possivel inspecao/bloqueio): $($_.Exception.InnerException.Message -replace '\s+', ' ')" }
      $st = $tls
    }
    $req = [Text.Encoding]::ASCII.GetBytes("GET $($u.PathAndQuery) HTTP/1.1`r`nHost: $($u.Host)`r`nUser-Agent: rede-escola/1`r`nConnection: close`r`n`r`n")
    $st.Write($req, 0, $req.Length)
    $rd = [IO.StreamReader]::new($st, [Text.Encoding]::ASCII)
    $linha = $rd.ReadLine(); $loc = ''
    for ($k = 0; $k -lt 40; $k++) { $h = $rd.ReadLine(); if (-not $h) { break }; if ($h -match '^Location:\s*(\S+)') { $loc = ([Uri]::new($u, $Matches[1])).Host } }
    $cod = if ($linha -match '^HTTP/\S+\s+(\d{3})') { $Matches[1] } else { '???' }
    return ("{0} {1:N0} ms{2}" -f $cod, $t0.ElapsedMilliseconds, $(if ($loc) { " -> $loc" } else { '' }))
  } catch { return "falhou: $($_.Exception.Message -replace '\s+', ' ')" } finally { $s.Dispose() }
}

if ($i.Wifi) {
  $ipw = (Get-NetIPConfiguration -InterfaceIndex $i.Wifi.ifIndex).IPv4Address.IPAddress | Select-Object -First 1
  $dnsw = (Get-NetIPConfiguration -InterfaceIndex $i.Wifi.ifIndex).DNSServer | Where-Object AddressFamily -eq 2 | ForEach-Object { $_.ServerAddresses } | Select-Object -First 1
  L '## O que passa pelo Wi-Fi da escola (codigo HTTP, tempo e para onde redireciona)'
  if (Get-Process warp-svc -ErrorAction SilentlyContinue) {
    L '> WARP ativo neste PC: ele barra conexoes fora do tunel dele, entao "sem conexao" aqui pode ser o WARP, nao a escola (medido em casa 25/11). Vale a parte do celular.'
  }
  $alvos = @(
    @('teste do Android (204 = internet livre)', 'http://connectivitycheck.gstatic.com/generate_204'),
    @('teste do Windows', 'http://www.msftconnecttest.com/connecttest.txt'),
    @('SED', 'https://sed.educacao.sp.gov.br/'),
    @('Sala do Futuro professor', 'https://saladofuturoprofessor.educacao.sp.gov.br/'),
    @('API Sala do Futuro', 'https://edusp-api.ip.tv/'),
    @('login gov.br SP', 'https://idp.sp.gov.br/'),
    @('Microsoft login', 'https://login.microsoftonline.com/'),
    @('Claude', 'https://claude.ai/'),
    @('API da Anthropic', 'https://api.anthropic.com/'),
    @('GitHub', 'https://github.com/'),
    @('Tailscale (controle)', 'https://controlplane.tailscale.com/'),
    @('Tailscale (relay DERP)', 'https://derp1.tailscale.com/'),
    @('Google', 'https://www.google.com/'),
    @('DNS por HTTPS (AdGuard)', 'https://dns.adguard-dns.com/resolve?name=example.com'))
  foreach ($t in $alvos) { L ("- {0}: {1}" -f $t[0], (Testa-Url $t[1] $ipw $dnsw)) }
  L ''
  L '## DNS da escola'
  foreach ($n in 'sed.educacao.sp.gov.br', 'claude.ai', 'controlplane.tailscale.com', 'dns.adguard-dns.com') {
    $t0 = Get-Date
    $res = Resolve-DnsName $n -Server $dnsw -Type A -DnsOnly -QuickTimeout -ErrorAction SilentlyContinue | Where-Object Type -eq 'A' | Select-Object -First 1
    $ms = [int]((Get-Date) - $t0).TotalMilliseconds
    L ("- {0}: {1} ({2} ms)" -f $n, $(if ($res) { $res.IPAddress } else { 'SEM RESPOSTA ou bloqueado' }), $ms)
  }
  # filtro por DNS: compara a resposta do DNS da escola com a do Google por HTTPS (pela internet do USB). Diferente = filtro/troca.
  L ''
  L '## Filtro por DNS (DNS da escola x Google por HTTPS)'
  $nomes = 'claude.ai', 'api.anthropic.com', 'console.anthropic.com', 'github.com', 'raw.githubusercontent.com', 'objects.githubusercontent.com',
    'crates.io', 'static.crates.io', 'static.rust-lang.org', 'pypi.org', 'files.pythonhosted.org', 'gemini.google.com', 'aistudio.google.com',
    'chatgpt.com', 'controlplane.tailscale.com', 'login.tailscale.com', 'derp1.tailscale.com', 'dns.adguard-dns.com', 'dns.google',
    'cloudflare-dns.com', 'one.one.one.one', 'web.whatsapp.com', 'www.youtube.com', 'drive.google.com', 'onedrive.live.com',
    'teams.microsoft.com', 'outlook.office.com', 'sed.educacao.sp.gov.br', 'saladofuturoprofessor.educacao.sp.gov.br', 'edusp-api.ip.tv',
    'cmsp.ip.tv', 'idp.sp.gov.br', 'sso.acesso.gov.br', 'www.doe.sp.gov.br', 'f-droid.org', 'play.googleapis.com', 'connectivitycheck.gstatic.com'
  $iguais = 0; $bloq = [System.Collections.Generic.List[string]]::new()
  foreach ($n in $nomes) {
    $e = @(Resolve-DnsName $n -Server $dnsw -Type A -DnsOnly -QuickTimeout -ErrorAction SilentlyContinue | Where-Object Type -eq 'A' | ForEach-Object IPAddress)
    $g = @()
    try { $g = @((Invoke-RestMethod -TimeoutSec 8 "https://dns.google/resolve?name=$n&type=A").Answer | Where-Object type -eq 1 | ForEach-Object data) } catch {}
    $priv = @($e | Where-Object { $_ -match '^(10\.|172\.(1[6-9]|2\d|3[01])\.|192\.168\.|0\.0\.0\.0|127\.)' })
    if (-not $e.Count) { $bloq.Add("$n (sem resposta / NXDOMAIN)") }
    elseif ($priv.Count) { $bloq.Add("$n -> $($priv -join ',') (endereco interno = pagina de bloqueio?)") }
    elseif ($g.Count -and -not ($e | Where-Object { $g -contains $_ })) { $bloq.Add("$n -> $($e[0]) (Google: $($g[0]); pode ser so CDN diferente)") }
    else { $iguais++ }
  }
  L "- $iguais de $($nomes.Count) nomes com a mesma resposta"
  foreach ($b in $bloq) { L "- DIFERENTE: $b" }
  L ''
  L '## Portas de saida pelo Wi-Fi (so conexao TCP a servidores publicos conhecidos, nada da rede interna)'
  # conexao TCP presa ao IP do Wi-Fi: DNS privado do celular (853) e o UDP/TCP que a Tailscale tenta (443 do DERP ja foi acima)
  foreach ($p in @(@('DNS privado do celular (AdGuard, 853)', '94.140.14.14', 853), @('DNS por TLS do Google (853)', '8.8.8.8', 853),
                   @('HTTPS Cloudflare (443)', '1.1.1.1', 443), @('SSH do GitHub (22)', '140.82.112.3', 22), @('SSH do GitHub por 443', '140.82.112.35', 443))) {
    $s = [System.Net.Sockets.Socket]::new([System.Net.Sockets.AddressFamily]::InterNetwork, [System.Net.Sockets.SocketType]::Stream, [System.Net.Sockets.ProtocolType]::Tcp)
    try {
      $s.Bind([System.Net.IPEndPoint]::new([System.Net.IPAddress]::Parse($ipw), 0))
      $ok = $s.ConnectAsync($p[1], $p[2]).Wait(5000)
      $nao = if ($p[2] -eq 853) { 'BLOQUEADO (o DNS privado do Android cai para o DNS da escola)' } else { 'BLOQUEADO' }
      L ("- {0}: {1}" -f $p[0], $(if ($ok -and $s.Connected) { 'passa' } else { $nao }))
    } catch { L ("- {0}: BLOQUEADO" -f $p[0]) } finally { $s.Dispose() }
  }
  L ''
}

if ($Celular) {
  L '## A12 (cabo USB)'
  $serial = (adb devices | Select-String '^\S+\s+device$' | Where-Object { $_ -notmatch ':' } | Select-Object -First 1) -replace '\s+device$', ''
  if (-not $serial) { L '- celular nao encontrado no cabo (Depuracao USB ligada?)' }
  else {
    $redes = adb -s $serial shell "dumpsys connectivity | grep -E '^ *NetworkAgentInfo'" 2>$null
    foreach ($l in $redes) {
      $tipo = [regex]::Match($l, 'ni\{[^}]*\}').Value
      $cap = [regex]::Match($l, 'Capabilities: [A-Z_&]*').Value
      $flags = @('VALIDATED', 'CAPTIVE_PORTAL', 'PARTIAL_CONNECTIVITY', 'INTERNET', 'NOT_VPN') | Where-Object { $cap -match "(^|&| )$_(&|$)" }
      L "- $tipo :: $($flags -join ' ')"
    }
    L "- rede padrao: $((adb -s $serial shell 'dumpsys connectivity | grep -m1 mDefaultNetwork' 2>$null).Trim())"
    L '- ultimos testes do Android (NetworkMonitor):'
    $wi = (adb -s $serial shell "dumpsys wifi | grep -m1 'mWifiInfo'" 2>$null) -join ' '
    $pega = foreach ($k in 'SSID', 'Security type', 'Wi-Fi standard', 'RSSI', 'Link speed', 'Frequency', 'Tx Link speed', 'Rx Link speed') { if ($wi -match "$k\s*:\s*([^,]+)") { "$k=$($Matches[1].Trim())" } }
    L "- Wi-Fi do celular: $($pega -join ' | ')"
    L "- DNS privado: $((adb -s $serial shell 'settings get global private_dns_mode' 2>$null).Trim()); dados moveis ligados: $((adb -s $serial shell 'settings get global mobile_data' 2>$null).Trim())"
    $nm = adb -s $serial shell "logcat -d -b main 2>/dev/null | grep -E 'NetworkMonitor' | grep -iE 'probe|validat|captive|partial|PROBE_|Redirect' | grep -v adbd | tail -n 25" 2>$null
    foreach ($l in $nm) { $x = ($l -replace '^\S+\s+\S+\s+\d+\s+\d+\s+', '') -replace 'request=\{.*$', ''; L ("    " + $x.Substring(0, [Math]::Min(170, $x.Length))) }
    # o mesmo teste de rede que o celular faz sozinho (Termux, so codigos e tempos), pela rede padrao do celular naquela hora
    $chave = Join-Path $env:USERPROFILE '.ssh\a12_termux'
    $ssh = 'C:\Program Files\Git\usr\bin\ssh.exe'
    if ((Test-Path $chave) -and (Test-Path $ssh)) {
      adb -s $serial forward tcp:8022 tcp:8022 2>$null | Out-Null
      $uid = ((adb -s $serial shell 'dumpsys package com.termux | grep -m1 userId=' 2>$null) -replace '\D', '')
      if ($uid) {
        L '- teste de rede do celular (padrao / so IPv4 / so IPv6):'
        $o = & $ssh -i $chave -p 8022 -o BatchMode=yes -o ConnectTimeout=10 -o StrictHostKeyChecking=accept-new ("u0_a" + ([int]$uid - 10000) + '@127.0.0.1') 'test -x ~/teste_rede.sh && ~/teste_rede.sh || echo "(sem ~/teste_rede.sh no Termux)"' 2>&1
        foreach ($l in $o) { L "    $l" }
      }
    }
  }
  L ''
}

$arq = Join-Path $pasta ((Get-Date -Format 'yyyy-MM-dd-HHmm') + '.md')
$r | Set-Content -Encoding utf8 $arq
Write-Host ''
Write-Host "Relatorio: $arq"
