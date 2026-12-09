//! Telemetria offline (08/12/2026, pedido do Rafael: "todas as telemetrias possiveis devem funcionar offline tambem").
//!
//! O PC le estas medidas AO VIVO pelo adb (univo-telemetria, src/android.rs, SCRIPT_BASICO). Sem o PC (rua, escola,
//! PC desligado) elas se perdiam. Agora o vigia grava as MESMAS chaves no spool, 1 vez por minuto, com o MESMO calculo
//! do PC. Sem dupla contagem: o leitor do spool no PC so grava um (chave, minuto) destas que o ao vivo NAO tenha
//! (ESPELHO, em univo-telemetria/src/spool.rs). Por isso o celular grava sempre, sem precisar saber se o PC esta perto.
//!
//! Privacidade: do `dumpsys wifi` sai so o numero do RSSI (o grep -o roda no celular; SSID/BSSID nunca entram aqui);
//! do `df`, so numeros. Custo medido no A12: cada dumpsys ~20 ms, 1 vez por minuto.

use std::time::{Duration, Instant};

pub const INTERVALO: Duration = Duration::from_secs(60);

/// Os comandos que o shell pode rodar (o sysfs da bateria e da tela e fechado ao shell). Marcas @@ separam as secoes.
pub const SCRIPT: &str = "echo @@bat; dumpsys battery | head -n 20; \
echo @@power; dumpsys power | grep -m1 mWakefulness=; \
echo @@wifi; dumpsys wifi | grep -m1 mWifiInfo | grep -o -E 'RSSI: -?[0-9]+'; \
echo @@arm; echo i; df -k /data | tail -n 1; echo c; df -k /storage/*-* 2>/dev/null | tail -n +2; \
echo @@fim";

/// Texto de uma secao `@@nome` ate a proxima `@@`.
pub fn secao<'a>(txt: &'a str, nome: &str) -> &'a str {
    let marca = format!("@@{nome}\n");
    let Some(i) = txt.find(&marca) else { return "" };
    let resto = &txt[i + marca.len()..];
    match resto.find("@@") {
        Some(f) => &resto[..f],
        None => resto,
    }
}

fn campo<'a>(txt: &'a str, nome: &str) -> Option<&'a str> {
    let i = txt.find(nome)? + nome.len();
    txt[i..].split(|c: char| c.is_whitespace() || c == ',' || c == '}').next()
}

/// `dumpsys battery` -> (nivel %, temp C, tensao V, carregando 0/1). Igual ao parse_bateria do PC.
pub fn bateria(txt: &str) -> Vec<(&'static str, f64)> {
    let mut campos: Vec<(&str, &str)> = Vec::new();
    for l in txt.lines() {
        if let Some((k, v)) = l.trim().split_once(':') {
            let k = k.trim();
            if !campos.iter().any(|(c, _)| *c == k) {
                campos.push((k, v.trim()));
            }
        }
    }
    let texto = |k: &str| campos.iter().find(|(c, _)| *c == k).map(|(_, v)| *v);
    let num = |k: &str| texto(k).and_then(|v| v.parse::<f64>().ok());
    let escala = num("scale").filter(|s| *s > 0.0).unwrap_or(100.0);
    let fontes = ["AC powered", "USB powered", "Wireless powered"];
    let algum = fontes.iter().any(|f| texto(f).is_some()) || texto("status").is_some();
    let ligado = fontes.iter().any(|f| texto(f) == Some("true"));
    let mut v = Vec::new();
    if let Some(l) = num("level") {
        v.push(("bateria.nivel_pct", l * 100.0 / escala));
    }
    if let Some(t) = num("temperature") {
        v.push(("bateria.temp_c", t / 10.0));
    }
    if let Some(t) = num("voltage") {
        v.push(("bateria.tensao_v", if t > 100.0 { t / 1000.0 } else { t }));
    }
    if algum {
        v.push(("bateria.carregando", if ligado || num("status") == Some(2.0) { 1.0 } else { 0.0 }));
    }
    v
}

/// `mWakefulness=Awake` -> tela ligada.
pub fn tela_ligada(txt: &str) -> Option<f64> {
    campo(txt, "mWakefulness=").map(|v| if v == "Awake" { 1.0 } else { 0.0 })
}

/// RSSI do Wi-Fi; -127 (desconectado) fica de fora.
pub fn rssi(txt: &str) -> Option<f64> {
    let i = txt.find("RSSI:")? + 5;
    let v: f64 = txt[i..].split_whitespace().next()?.trim_end_matches(',').parse().ok()?;
    (v > -127.0 && v < 0.0).then_some(v)
}

/// Linhas do `df -k` depois das marcas "i" (interna) e "c" (cartao; so o primeiro). Igual ao PC.
pub fn armazenamento(txt: &str) -> Vec<(String, f64)> {
    let mut v = Vec::new();
    let mut qual = "";
    let mut ja_cartao = false;
    for l in txt.lines() {
        let p: Vec<&str> = l.split_whitespace().collect();
        let gb = |kb: f64| (kb / 1_048_576.0 * 10.0).round() / 10.0;
        match p.as_slice() {
            ["i"] => qual = "interna",
            ["c"] => qual = "cartao",
            [_, total, _, livre, ..] if !qual.is_empty() && !(qual == "cartao" && ja_cartao) => {
                if let (Ok(t), Ok(l)) = (total.parse::<f64>(), livre.parse::<f64>()) {
                    if t > 0.0 {
                        v.push((format!("armazenamento.{qual}_livre_gb"), gb(l)));
                        v.push((format!("armazenamento.{qual}_uso_pct"), ((t - l) / t * 100.0).round()));
                        ja_cartao |= qual == "cartao";
                    }
                }
            }
            _ => {}
        }
    }
    v
}

/// 1a linha de /proc/stat -> (total, ocioso = idle + iowait).
pub fn stat_cpu(txt: &str) -> Option<(u64, u64)> {
    let l = txt.lines().find(|l| l.starts_with("cpu "))?;
    let n: Vec<u64> = l.split_whitespace().skip(1).take(8).filter_map(|x| x.parse().ok()).collect();
    if n.len() < 4 {
        return None;
    }
    Some((n.iter().fold(0u64, |a, b| a.saturating_add(*b)), n[3].saturating_add(n.get(4).copied().unwrap_or(0))))
}

/// /proc/net/dev -> (rx, tx) das interfaces reais (sem lo, tunel da VPN nem dummy: contariam o mesmo trafego 2 vezes).
pub fn net_dev(txt: &str) -> Option<(u64, u64)> {
    let (mut rx, mut tx, mut achou) = (0u64, 0u64, false);
    for l in txt.lines() {
        let Some((nome, resto)) = l.split_once(':') else { continue };
        let nome = nome.trim();
        if nome.is_empty() || nome.contains(' ') || nome.contains('|') {
            continue;
        }
        let c: Vec<u64> = resto.split_whitespace().filter_map(|x| x.parse().ok()).collect();
        if c.len() < 9 {
            continue;
        }
        achou = true;
        let virtual_ = nome == "lo"
            || ["tun", "dummy", "ip6tnl", "sit", "ip_vti", "ip6_vti", "tunl"].iter().any(|p| nome.starts_with(p));
        if !virtual_ {
            rx = rx.saturating_add(c[0]);
            tx = tx.saturating_add(c[8]);
        }
    }
    achou.then_some((rx, tx))
}

/// O que se le a cada minuto (texto cru; separado para testar sem aparelho).
pub struct Fontes {
    pub script: String,
    pub meminfo: String,
    pub loadavg: String,
    pub stat: String,
    pub netdev: String,
}

#[derive(Default)]
pub struct Coletor {
    ultima: Option<Instant>,
    stat: Option<(u64, u64)>,
    rede: Option<(u64, u64, Instant)>,
}

impl Coletor {
    pub fn na_hora(&self, agora: Instant) -> bool {
        self.ultima.map_or(true, |t| agora.saturating_duration_since(t) >= INTERVALO)
    }

    /// Medidas com as chaves do PC. CPU e rede precisam de 2 leituras: a 1a so guarda o ponto de partida.
    pub fn coletar(&mut self, agora: Instant, f: &Fontes) -> Vec<(String, f64)> {
        self.ultima = Some(agora);
        let mut v: Vec<(String, f64)> = bateria(secao(&f.script, "bat")).into_iter().map(|(k, x)| (k.to_string(), x)).collect();
        if let Some(x) = tela_ligada(secao(&f.script, "power")) {
            v.push(("tela.ligada".into(), x));
        }
        if let Some(x) = rssi(secao(&f.script, "wifi")) {
            v.push(("wifi.rssi_dbm".into(), x));
        }
        v.extend(armazenamento(secao(&f.script, "arm")));
        if let Some(kb) = f.meminfo.lines().find(|l| l.starts_with("MemAvailable:")).and_then(|l| l.split_whitespace().nth(1)).and_then(|x| x.parse::<f64>().ok()) {
            v.push(("ram.disponivel_mb".into(), kb / 1024.0));
        }
        if let Some(x) = f.loadavg.split_whitespace().next().and_then(|x| x.parse::<f64>().ok()) {
            v.push(("carga.1min".into(), x));
        }
        if let Some(st) = stat_cpu(&f.stat) {
            if let Some((t0, i0)) = self.stat {
                if let (Some(dt), Some(di)) = (st.0.checked_sub(t0), st.1.checked_sub(i0)) {
                    if dt > 0 {
                        v.push(("cpu.total_pct".into(), (dt - di.min(dt)) as f64 * 100.0 / dt as f64));
                    }
                }
            }
            self.stat = Some(st);
        }
        if let Some((rx, tx)) = net_dev(&f.netdev) {
            if let Some((rx0, tx0, t0)) = self.rede {
                let dt = agora.saturating_duration_since(t0).as_secs_f64();
                if dt > 0.5 {
                    // contador zerado (interface recriada) = sem amostra
                    if let Some(d) = rx.checked_sub(rx0) {
                        v.push(("rede.rx_kbs".into(), d as f64 / dt / 1024.0));
                    }
                    if let Some(d) = tx.checked_sub(tx0) {
                        v.push(("rede.tx_kbs".into(), d as f64 / dt / 1024.0));
                    }
                }
            }
            self.rede = Some((rx, tx, agora));
        }
        v.retain(|(_, x)| x.is_finite());
        v
    }
}

/// Le as fontes do aparelho (so o shell le /proc/stat; o Termux nao).
pub fn ler_fontes() -> Fontes {
    let script = std::process::Command::new("/system/bin/sh")
        .args(["-c", SCRIPT])
        .stdin(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .output()
        .map(|o| String::from_utf8_lossy(&o.stdout).into_owned())
        .unwrap_or_default();
    Fontes {
        script,
        meminfo: crate::sistema::ler("/proc/meminfo"),
        loadavg: crate::sistema::ler("/proc/loadavg"),
        stat: crate::sistema::ler("/proc/stat"),
        netdev: crate::sistema::ler("/proc/net/dev"),
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    const SAIDA: &str = "@@bat\nCurrent Battery Service state:\n  AC powered: false\n  USB powered: true\n  status: 2\n  level: 87\n  scale: 100\n  voltage: 4123\n  temperature: 312\n@@power\n  mWakefulness=Asleep\n@@wifi\nRSSI: -61\n@@arm\ni\n/dev/block/dm-8 53762032 30987628 22643332 58% /data\nc\n/dev/fuse 124835328 26000000 98835328 21% /storage/1A2B-3C4D\n/dev/fuse 1 1 0 100% /storage/OUTRO-1\n@@fim\n";

    fn fontes(stat: &str, net: &str) -> Fontes {
        Fontes {
            script: SAIDA.into(),
            meminfo: "MemTotal: 3800000 kB\nMemFree: 100 kB\nMemAvailable: 1048576 kB\n".into(),
            loadavg: "7.25 6.10 5.00 3/900 123\n".into(),
            stat: stat.into(),
            netdev: net.into(),
        }
    }

    fn net(rx_wlan: u64, rx_tun: u64) -> String {
        format!("Inter-|Receive\n face |bytes\n    lo: 999 0 0 0 0 0 0 0 999 0 0 0 0 0 0 0\n wlan0: {rx_wlan} 0 0 0 0 0 0 0 2048 0 0 0 0 0 0 0\n  tun0: {rx_tun} 0 0 0 0 0 0 0 5 0 0 0 0 0 0 0\n")
    }

    fn de(v: &[(String, f64)], k: &str) -> Option<f64> {
        v.iter().find(|(c, _)| c == k).map(|x| x.1)
    }

    #[test]
    fn mesmas_chaves_e_contas_do_pc() {
        let mut c = Coletor::default();
        let t0 = Instant::now();
        let v = c.coletar(t0, &fontes("cpu  100 0 100 700 100 0 0 0\n", &net(0, 0)));
        assert_eq!(de(&v, "bateria.nivel_pct"), Some(87.0));
        assert_eq!(de(&v, "bateria.temp_c"), Some(31.2));
        assert_eq!(de(&v, "bateria.tensao_v"), Some(4.123));
        assert_eq!(de(&v, "bateria.carregando"), Some(1.0));
        assert_eq!(de(&v, "tela.ligada"), Some(0.0));
        assert_eq!(de(&v, "wifi.rssi_dbm"), Some(-61.0));
        assert_eq!(de(&v, "armazenamento.interna_uso_pct"), Some(58.0));
        assert_eq!(de(&v, "armazenamento.interna_livre_gb"), Some(21.6));
        assert_eq!(de(&v, "armazenamento.cartao_livre_gb"), Some(94.3));
        assert_eq!(v.iter().filter(|(k, _)| k == "armazenamento.cartao_uso_pct").count(), 1, "so o 1o cartao");
        assert_eq!(de(&v, "ram.disponivel_mb"), Some(1024.0));
        assert_eq!(de(&v, "carga.1min"), Some(7.25));
        // 1a leitura: CPU e rede so guardam o ponto de partida
        assert_eq!(de(&v, "cpu.total_pct"), None);
        assert_eq!(de(&v, "rede.rx_kbs"), None);
        assert!(!c.na_hora(t0 + Duration::from_secs(59)));
        let t1 = t0 + Duration::from_secs(60);
        assert!(c.na_hora(t1));
        // +200 ocupado e +800 ocioso = 20 %; wlan0 +61440 B em 60 s = 1 KB/s; o tun0 (VPN) nao entra
        let v = c.coletar(t1, &fontes("cpu  200 0 200 1400 200 0 0 0\n", &net(61_440, 9_999_999)));
        assert_eq!(de(&v, "cpu.total_pct"), Some(20.0));
        assert_eq!(de(&v, "rede.rx_kbs"), Some(1.0));
        assert_eq!(de(&v, "rede.tx_kbs"), Some(0.0));
    }

    #[test]
    fn wifi_desligado_e_contador_zerado_nao_viram_amostra() {
        assert_eq!(rssi("RSSI: -127"), None);
        assert_eq!(rssi(""), None);
        let mut c = Coletor::default();
        let t0 = Instant::now();
        c.coletar(t0, &fontes("cpu  1 0 1 1 0\n", &net(5000, 0)));
        let v = c.coletar(t0 + INTERVALO, &fontes("cpu  1 0 1 1 0\n", &net(10, 0)));
        assert_eq!(de(&v, "rede.rx_kbs"), None, "interface recriada: contador voltou");
        assert_eq!(de(&v, "cpu.total_pct"), None, "sem tempo de CPU passado");
    }

    #[test]
    fn secoes_e_saida_vazia() {
        assert_eq!(secao(SAIDA, "wifi"), "RSSI: -61\n");
        assert_eq!(secao("nada", "bat"), "");
        let mut c = Coletor::default();
        let v = c.coletar(Instant::now(), &Fontes { script: String::new(), meminfo: String::new(), loadavg: String::new(), stat: String::new(), netdev: String::new() });
        assert!(v.is_empty(), "sem dumpsys (comando falhou) nao inventa medida: {v:?}");
    }

    #[test]
    fn script_so_le() {
        for proibido in ["settings put", "pm ", "am ", "rm ", ">", "svc ", "cmd "] {
            assert!(!SCRIPT.replace("2>/dev/null", "").contains(proibido), "o script do offline so pode ler: {proibido}");
        }
    }
}
