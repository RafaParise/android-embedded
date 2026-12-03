//! Spool do univo-telemetria (01/12/2026): o vigia grava, o PC le pelo adb (cabo, DMZ, Wi-Fi ou Tailscale) e nunca apaga.
//!
//! Formato combinado (JSONL, 1 objeto por linha, ASCII):
//!   {"ts":<epoch s>,"tipo":"valor","dispositivo":"a12","chave":"<[a-z0-9._]{1,64}>","v":<numero>}
//!   {"ts":<epoch s>,"tipo":"evento","dispositivo":"a12","nome":"<[a-z0-9_]{1,40}>","detalhe":{<raso>}}
//! Arquivo do dia (Brasilia) AAAAMMDD.jsonl em /data/local/tmp/univo-tel/spool (0700/0600, so o shell le). O rodizio e
//! daqui: guarda TUDO (pedido do Rafael, 02/12/2026: banco offline sem limite) e so apaga o mais velho se passar de 5 GB.
//! Privacidade: so numeros e nomes de processo ja filtrados; texto do detalhe passa por `texto_seguro` (sem @, sem /).
//! Valores: 1 linha por minuto por chave (agregado das leituras de 10-15 s do vigia), nunca a cada leitura.

use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

pub const PASTA_PADRAO: &str = "/data/local/tmp/univo-tel/spool";
pub const TETO_TOTAL: u64 = 5 * 1000 * 1000 * 1000;
pub const DIAS: u64 = 36_500; // ~100 anos: quem segura o tamanho e o teto

/// Pasta do spool (A12M_SPOOL muda; "off" desliga).
pub fn pasta() -> Option<PathBuf> {
    match std::env::var("A12M_SPOOL") {
        Ok(v) if v == "off" => None,
        Ok(v) if !v.is_empty() => Some(PathBuf::from(v)),
        _ => Some(PathBuf::from(PASTA_PADRAO)),
    }
}

/// Dia de Brasilia (UTC-3 fixo, igual ao `iso_brasilia`) como AAAAMMDD.
pub fn dia(ts: u64) -> String {
    crate::leitura::iso_brasilia(ts)[..10].replace('-', "")
}

fn chave_ok(c: &str) -> bool {
    (1..=64).contains(&c.len()) && c.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'.' || b == b'_')
}

fn nome_ok(c: &str) -> bool {
    (1..=40).contains(&c.len()) && c.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
}

/// Numero JSON com ate 2 casas; NaN e infinito nao viram linha.
fn num(v: f64) -> Option<String> {
    v.is_finite().then(|| {
        let r = (v * 100.0).round() / 100.0;
        if r.fract() == 0.0 && r.abs() < 1e15 { format!("{}", r as i64) } else { format!("{r}") }
    })
}

/// Texto curto do detalhe: so [A-Za-z0-9._:-], ate 40 (nome de processo ou pacote). Nada de @, /, espaco ou aspas.
pub fn texto_seguro(s: &str) -> String {
    s.chars().filter(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | ':' | '-')).take(40).collect()
}

/// Valor de um campo do detalhe (raso).
pub enum Det {
    N(f64),
    B(bool),
    T(String),
}

pub fn linha_valor(ts: u64, chave: &str, v: f64) -> Option<String> {
    if !chave_ok(chave) {
        return None;
    }
    Some(format!("{{\"ts\":{ts},\"tipo\":\"valor\",\"dispositivo\":\"a12\",\"chave\":\"{chave}\",\"v\":{}}}", num(v)?))
}

pub fn linha_evento(ts: u64, nome: &str, detalhe: &[(&str, Det)]) -> Option<String> {
    if !nome_ok(nome) {
        return None;
    }
    let mut campos = Vec::new();
    for (k, d) in detalhe {
        if !nome_ok(k) {
            continue;
        }
        let v = match d {
            Det::N(x) => match num(*x) {
                Some(n) => n,
                None => continue,
            },
            Det::B(b) => b.to_string(),
            Det::T(t) => format!("\"{}\"", texto_seguro(t)),
        };
        campos.push(format!("\"{k}\":{v}"));
    }
    Some(format!(
        "{{\"ts\":{ts},\"tipo\":\"evento\",\"dispositivo\":\"a12\",\"nome\":\"{nome}\",\"detalhe\":{{{}}}}}",
        campos.join(",")
    ))
}

/// Arquivos do spool (AAAAMMDD.jsonl), do mais velho ao mais novo, com o tamanho.
fn arquivos(p: &Path) -> Vec<(String, u64)> {
    let mut v: Vec<(String, u64)> = fs::read_dir(p)
        .map(|d| {
            d.flatten()
                .filter_map(|e| {
                    let n = e.file_name().to_string_lossy().to_string();
                    let ok = n.len() == 14 && n.ends_with(".jsonl") && n[..8].bytes().all(|b| b.is_ascii_digit());
                    ok.then(|| (n, e.metadata().map(|m| m.len()).unwrap_or(0)))
                })
                .collect()
        })
        .unwrap_or_default();
    v.sort();
    v
}

/// Rodizio: apaga o que passou de DIAS e, se o total passa do teto, os mais velhos ate caber (o de hoje
/// fica por ultimo). Devolve quantos bytes ainda cabem hoje.
pub fn rodizio(p: &Path, ts: u64, teto: u64) -> u64 {
    let limite = dia(ts.saturating_sub(DIAS * 86_400));
    let hoje = format!("{}.jsonl", dia(ts));
    let mut total = 0u64;
    let mut ficam = Vec::new();
    for (n, tam) in arquivos(p) {
        if n[..8] < *limite {
            let _ = fs::remove_file(p.join(&n));
        } else {
            total += tam;
            ficam.push((n, tam));
        }
    }
    for (n, tam) in ficam {
        if total < teto || n == hoje {
            break;
        }
        if fs::remove_file(p.join(&n)).is_ok() {
            total -= tam;
        }
    }
    teto.saturating_sub(total)
}

/// Escritor do spool: abre a pasta uma vez, roda o rodizio na troca de dia e a cada ~1 MB gravado.
pub struct Spool {
    pasta: PathBuf,
    teto: u64,
    dia: String,
    cabe: u64,
    desde_rodizio: u64,
}

impl Spool {
    pub fn novo(pasta: PathBuf, teto: u64) -> Option<Spool> {
        crate::preparar_pasta(&pasta).ok()?;
        Some(Spool { pasta, teto, dia: String::new(), cabe: 0, desde_rodizio: 0 })
    }

    /// Grava as linhas no arquivo do dia de `ts`. Sem espaco (teto) ou com erro de disco: descarta, sem parar o vigia.
    pub fn gravar(&mut self, ts: u64, linhas: &[String]) {
        if linhas.is_empty() {
            return;
        }
        let d = dia(ts);
        if d != self.dia || self.desde_rodizio > 1_000_000 {
            self.cabe = rodizio(&self.pasta, ts, self.teto);
            self.dia = d;
            self.desde_rodizio = 0;
        }
        let mut bloco = String::new();
        for l in linhas {
            bloco.push_str(l);
            bloco.push('\n');
        }
        let n = bloco.len() as u64;
        if n > self.cabe {
            return;
        }
        let arq = self.pasta.join(format!("{}.jsonl", self.dia));
        if let Ok(mut f) = crate::abrir_privado(&arq, true) {
            if f.write_all(bloco.as_bytes()).is_ok() {
                self.cabe -= n;
                self.desde_rodizio += n;
            }
        }
    }
}

/// Uma leitura do vigia (a cada 10-15 s).
pub struct Amostra {
    pub espera: [f64; 3],
    pub avg10: [f64; 3],
    pub disp_mb: Option<u64>,
    pub swap_mb: Option<u64>,
    pub ap_c: Option<f64>,
    pub bat_c: Option<f64>,
    pub tuneis: usize,
}

/// Agregado do minuto: media e maximo da espera (PSI), maximo do avg10, minimo da memoria disponivel, ultimo swap,
/// maximo das temperaturas e ultimo numero de tuneis.
#[derive(Default)]
struct Minuto {
    inicio: u64,
    n: u32,
    soma_espera: [f64; 3],
    max_espera: [f64; 3],
    max_avg10: [f64; 3],
    disp_min: Option<u64>,
    swap: Option<u64>,
    ap: Option<f64>,
    bat: Option<f64>,
    tuneis: usize,
}

const RECURSOS: [&str; 3] = ["cpu", "mem", "io"];

fn maior(a: Option<f64>, b: Option<f64>) -> Option<f64> {
    match (a, b) {
        (Some(x), Some(y)) => Some(x.max(y)),
        (x, y) => x.or(y),
    }
}

impl Minuto {
    fn somar(&mut self, a: &Amostra) {
        self.n += 1;
        for i in 0..3 {
            self.soma_espera[i] += a.espera[i];
            self.max_espera[i] = self.max_espera[i].max(a.espera[i]);
            self.max_avg10[i] = self.max_avg10[i].max(a.avg10[i]);
        }
        if let Some(d) = a.disp_mb {
            self.disp_min = Some(self.disp_min.map_or(d, |m| m.min(d)));
        }
        self.swap = a.swap_mb.or(self.swap);
        self.ap = maior(self.ap, a.ap_c);
        self.bat = maior(self.bat, a.bat_c);
        self.tuneis = a.tuneis;
    }

    fn linhas(&self, extra: &[(String, f64)]) -> Vec<String> {
        let ts = self.inicio;
        let mut v: Vec<(String, f64)> = Vec::new();
        for (i, r) in RECURSOS.iter().enumerate() {
            v.push((format!("a12m.psi.{r}.espera_pct"), self.soma_espera[i] / f64::from(self.n.max(1))));
            v.push((format!("a12m.psi.{r}.espera_max_pct"), self.max_espera[i]));
            v.push((format!("a12m.psi.{r}.avg10_max"), self.max_avg10[i]));
        }
        if let Some(d) = self.disp_min {
            v.push(("a12m.ram.disponivel_min_mb".into(), d as f64));
        }
        if let Some(s) = self.swap {
            v.push(("a12m.swap.usado_mb".into(), s as f64));
        }
        if let Some(c) = self.ap {
            v.push(("a12m.temp.ap_max_c".into(), c));
        }
        if let Some(c) = self.bat {
            v.push(("a12m.temp.bat_max_c".into(), c));
        }
        v.push(("a12m.vpn.tuneis".into(), self.tuneis as f64));
        v.push(("a12m.amostras".into(), f64::from(self.n)));
        v.extend(extra.iter().cloned());
        v.iter().filter_map(|(k, x)| linha_valor(ts, k, *x)).collect()
    }
}

/// Junta as leituras por minuto de relogio; na virada devolve o minuto que fechou (ts = inicio do minuto).
#[derive(Default)]
pub struct Agregador {
    atual: Option<Minuto>,
}

impl Agregador {
    /// `extra` (zonas termicas do root, custo do proprio vigia) so e calculado na virada: por isso vem por funcao.
    pub fn amostra(&mut self, ts: u64, a: &Amostra, extra: impl FnOnce() -> Vec<(String, f64)>) -> Vec<String> {
        let min = ts - ts % 60;
        let mut saida = Vec::new();
        if let Some(m) = self.atual.as_ref() {
            if m.inicio != min {
                saida = m.linhas(&extra());
                self.atual = None;
            }
        }
        let m = self.atual.get_or_insert_with(|| Minuto { inicio: min, ..Minuto::default() });
        m.somar(a);
        saida
    }
}

/// Zonas termicas de /sys/class/thermal (texto "tipo miligraus" por linha) em chaves a12m.thermal.<tipo>_c.
/// Tipo vira [a-z0-9_] (ate 40); repetido ganha _2, _3; fora de -30..150 C e descartado.
pub fn zonas_termicas(texto: &str) -> Vec<(String, f64)> {
    let mut v: Vec<(String, f64)> = Vec::new();
    for l in texto.lines() {
        let mut c = l.split_whitespace();
        let (Some(tipo), Some(bruto)) = (c.next(), c.next()) else { continue };
        let Ok(x) = bruto.parse::<f64>() else { continue };
        let graus = if x.abs() >= 1000.0 { x / 1000.0 } else { x };
        if !(-30.0..=150.0).contains(&graus) {
            continue;
        }
        let base: String = tipo
            .chars()
            .map(|ch| if ch.is_ascii_alphanumeric() { ch.to_ascii_lowercase() } else { '_' })
            .take(40)
            .collect();
        if base.trim_matches('_').is_empty() {
            continue;
        }
        let mut chave = format!("a12m.thermal.{base}_c");
        let mut k = 2;
        while v.iter().any(|(n, _)| *n == chave) {
            chave = format!("a12m.thermal.{base}_{k}_c");
            k += 1;
        }
        v.push((chave, graus));
    }
    v
}

/// Le as zonas direto de uma pasta tipo /sys/class/thermal (funciona se o vigia ja roda como root, ou no teste).
pub fn ler_zonas(base: &Path) -> String {
    let mut s = String::new();
    let Ok(d) = fs::read_dir(base) else { return s };
    let mut zonas: Vec<PathBuf> = d
        .flatten()
        .map(|e| e.path())
        .filter(|p| p.file_name().is_some_and(|n| n.to_string_lossy().starts_with("thermal_zone")))
        .collect();
    zonas.sort();
    for z in zonas {
        let tipo = fs::read_to_string(z.join("type")).unwrap_or_default();
        let temp = fs::read_to_string(z.join("temp")).unwrap_or_default();
        if !tipo.trim().is_empty() && !temp.trim().is_empty() {
            s.push_str(&format!("{} {}\n", tipo.trim(), temp.trim()));
        }
    }
    s
}

#[cfg(test)]
mod testes {
    use super::*;

    fn pasta_teste(nome: &str) -> PathBuf {
        let p = std::env::temp_dir().join(format!("a12m-spool-{nome}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&p);
        fs::create_dir_all(&p).unwrap();
        p
    }

    /// Confere o contrato: chaves e tipos certos, ASCII, sem @ nem ://.
    fn valida(l: &str) {
        assert!(l.is_ascii() && !l.contains('@') && !l.contains("://") && !l.contains('\n'), "{l}");
        assert!(l.starts_with("{\"ts\":") && l.ends_with('}'), "{l}");
        assert!(l.contains("\"dispositivo\":\"a12\""), "{l}");
    }

    #[test]
    fn linha_de_valor_no_formato_combinado() {
        let l = linha_valor(1_794_762_298, "a12m.temp.ap_max_c", 41.256).unwrap();
        assert_eq!(l, "{\"ts\":1794762298,\"tipo\":\"valor\",\"dispositivo\":\"a12\",\"chave\":\"a12m.temp.ap_max_c\",\"v\":41.26}");
        assert_eq!(linha_valor(1, "a12m.amostras", 4.0).unwrap().rsplit(':').next(), Some("4}"));
        assert!(linha_valor(1, "Maiuscula", 1.0).is_none());
        assert!(linha_valor(1, "a12m.x", f64::NAN).is_none());
        assert!(linha_valor(1, &"a".repeat(65), 1.0).is_none());
    }

    #[test]
    fn evento_raso_e_texto_limpo() {
        let l = linha_evento(10, "a12m_pressao_inicio", &[
            ("cpu", Det::N(12.5)),
            ("aberto", Det::B(true)),
            ("top_cpu", Det::T("composer@2.1-service /data/user/0 http://x".into())),
            ("Ruim", Det::N(1.0)),
            ("nan", Det::N(f64::INFINITY)),
        ])
        .unwrap();
        valida(&l);
        assert!(l.ends_with("\"detalhe\":{\"cpu\":12.5,\"aberto\":true,\"top_cpu\":\"composer2.1-servicedatauser0http:x\"}}"), "{l}");
        assert!(linha_evento(1, "Nome-Ruim", &[]).is_none());
    }

    #[test]
    fn dia_de_brasilia() {
        assert_eq!(dia(1_794_762_298), "20261115");
        assert_eq!(dia(1_794_797_298), "20261115"); // 23:48 em Brasilia = 02:20 UTC do dia seguinte
    }

    #[test]
    fn agrega_por_minuto_e_fecha_na_virada() {
        let mut ag = Agregador::default();
        let a = |e: f64, disp: u64, ap: f64| Amostra {
            espera: [e, 1.0, 0.0],
            avg10: [e * 2.0, 0.5, 0.0],
            disp_mb: Some(disp),
            swap_mb: Some(300),
            ap_c: Some(ap),
            bat_c: None,
            tuneis: 1,
        };
        let base = 1_794_762_240; // inicio de minuto
        assert!(ag.amostra(base + 5, &a(10.0, 900, 40.0), Vec::new).is_empty());
        assert!(ag.amostra(base + 20, &a(30.0, 700, 45.0), Vec::new).is_empty());
        let linhas = ag.amostra(base + 65, &a(0.0, 1000, 30.0), || vec![("a12m.thermal.cpu_c".into(), 50.0)]);
        for l in &linhas {
            valida(l);
            assert!(l.starts_with(&format!("{{\"ts\":{base},")), "{l}");
        }
        let tem = |k: &str, v: &str| linhas.iter().any(|l| l.contains(&format!("\"chave\":\"{k}\",\"v\":{v}}}")));
        assert!(tem("a12m.psi.cpu.espera_pct", "20"), "media");
        assert!(tem("a12m.psi.cpu.espera_max_pct", "30"));
        assert!(tem("a12m.psi.cpu.avg10_max", "60"));
        assert!(tem("a12m.ram.disponivel_min_mb", "700"));
        assert!(tem("a12m.temp.ap_max_c", "45"));
        assert!(tem("a12m.thermal.cpu_c", "50"));
        assert!(tem("a12m.amostras", "2"));
        assert!(!linhas.iter().any(|l| l.contains("bat_max")), "sem leitura da bateria, sem linha");
        assert_eq!(linhas.len(), 9 + 1 + 1 + 1 + 1 + 1 + 1);
    }

    #[test]
    fn zonas_do_sys_viram_chaves_seguras() {
        let z = zonas_termicas("mtktscpu 45500\nbattery 31000\nmtktscpu 44000\nAP-Temp 39\nlixo abc\nfrio -274000\n@@ 40000\n");
        let k: Vec<&str> = z.iter().map(|(n, _)| n.as_str()).collect();
        assert_eq!(k, ["a12m.thermal.mtktscpu_c", "a12m.thermal.battery_c", "a12m.thermal.mtktscpu_2_c", "a12m.thermal.ap_temp_c"]);
        assert_eq!(z[0].1, 45.5);
        assert_eq!(z[3].1, 39.0);
        assert!(z.iter().all(|(n, _)| chave_ok(n)));
    }

    #[test]
    fn le_zonas_de_uma_pasta_como_a_do_sys() {
        let p = pasta_teste("zonas");
        for (i, (t, v)) in [("mtktscpu", "45000"), ("battery", "30000")].iter().enumerate() {
            let z = p.join(format!("thermal_zone{i}"));
            fs::create_dir_all(&z).unwrap();
            fs::write(z.join("type"), format!("{t}\n")).unwrap();
            fs::write(z.join("temp"), format!("{v}\n")).unwrap();
        }
        fs::create_dir_all(p.join("cooling_device0")).unwrap();
        assert_eq!(ler_zonas(&p), "mtktscpu 45000\nbattery 30000\n");
        let _ = fs::remove_dir_all(&p);
    }

    #[test]
    fn rodizio_apaga_velhos_e_segura_o_teto() {
        let p = pasta_teste("rodizio");
        let ts = 1_794_762_298; // 15/11/2026
        fs::write(p.join("20261101.jsonl"), "{}\n").unwrap(); // o mais velho: sai primeiro quando passa do teto
        fs::write(p.join("20261113.jsonl"), vec![b'x'; 600]).unwrap();
        fs::write(p.join("20261114.jsonl"), vec![b'x'; 300]).unwrap();
        fs::write(p.join("20261115.jsonl"), vec![b'x'; 50]).unwrap();
        fs::write(p.join("outro.txt"), "fica").unwrap();
        let cabe = rodizio(&p, ts, 900); // 950 bytes depois de tirar o velho: passa de 900, sai o 13
        let mut nomes: Vec<String> = fs::read_dir(&p).unwrap().flatten().map(|e| e.file_name().to_string_lossy().into()).collect();
        nomes.sort();
        assert_eq!(nomes, ["20261114.jsonl", "20261115.jsonl", "outro.txt"]);
        assert_eq!(cabe, 900 - 350);
        let _ = fs::remove_dir_all(&p);
    }

    #[test]
    fn escritor_grava_no_dia_e_respeita_o_teto() {
        let p = pasta_teste("escritor");
        let mut s = Spool::novo(p.clone(), 400).unwrap();
        let l = linha_valor(1_794_762_298, "a12m.amostras", 4.0).unwrap();
        s.gravar(1_794_762_298, &[l.clone(), l.clone()]);
        let txt = fs::read_to_string(p.join("20261115.jsonl")).unwrap();
        assert_eq!(txt.lines().count(), 2);
        // passou do teto: descarta em silencio, nao cresce
        s.gravar(1_794_762_298, &vec![l.clone(); 5]);
        assert_eq!(fs::read_to_string(p.join("20261115.jsonl")).unwrap().lines().count(), 2);
        // virou o dia: arquivo novo
        s.gravar(1_794_762_298 + 86_400, &[l]);
        assert!(p.join("20261116.jsonl").exists());
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            assert_eq!(fs::metadata(&p).unwrap().permissions().mode() & 0o777, 0o700);
            assert_eq!(fs::metadata(p.join("20261115.jsonl")).unwrap().permissions().mode() & 0o777, 0o600);
        }
        let _ = fs::remove_dir_all(&p);
    }
}
