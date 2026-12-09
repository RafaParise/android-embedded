//! Toques offline (08/12/2026, pedido do Rafael: "cada coisa que faço, até quando mexo nele tocando na tela, deve ir ao
//! banco offline para treinar minha IA").
//!
//! Porta fiel do rastreador do PC (univo-telemetria/src/android.rs: parse_getevent_pl, celula, Rastreador, decidir):
//! - a coordenada crua fica SÓ aqui dentro e vira célula da grade 6x12 (0..71) + tipo (toque, toque_longo, deslize);
//! - teclado aberto, tela bloqueada ou estado desconhecido/velho = toque DESCARTADO (só soma a contagem): coordenada
//!   no teclado ou no PIN revelaria senha;
//! - o estado (app em frente, bloqueio, teclado) só é consultado quando um dedo encosta e o guardado tem mais de 3 s:
//!   tela acesa sem toque não gasta nada (consultar a cada 3 s custaria ~180 ms de dumpsys a cada 3 s, medido no A12).
//! Sem dupla contagem: se o PC está capturando ao vivo (um `getevent` que não é o nosso), este para e confere de novo
//! a cada 10 s (e só começa depois de 2 conferências sem ele, 5 s entre elas: as janelas do PC são seguidas). Saída no spool, 1 vez por minuto: evento `toques` {app, celula, tipo, n} e `a12m.toques.descartados`.

use std::collections::HashMap;
use std::io::{BufRead, BufReader};
use std::process::{Command, Stdio};
use std::sync::{mpsc, Arc, Mutex};
use std::time::{Duration, Instant};

const COLUNAS: u32 = 6;
const LINHAS: u32 = 12;
const ESTADO_MAX: Duration = Duration::from_secs(6);
const REFRESCO: Duration = Duration::from_secs(3);
const CONFERE_PC: Duration = Duration::from_secs(10);

pub const SCRIPT_ESTADO: &str = "dumpsys input_method | grep -m1 mInputShown; \
dumpsys window | grep -e mCurrentFocus -e isKeyguardShowing -e mDreamingLockscreen";

/// A tela de toque achada no `getevent -pl`.
#[derive(Debug, Clone, PartialEq)]
pub struct TelaToque {
    pub dispositivo: String,
    pub max_x: u32,
    pub max_y: u32,
}

fn max_de(l: &str) -> Option<u32> {
    let i = l.find("max ")? + 4;
    l[i..].split(',').next()?.trim().parse().ok()
}

/// `getevent -pl`: o dispositivo com ABS_MT_POSITION_X/Y (de preferência o de nome "touchscreen") e os máximos.
pub fn parse_getevent_pl(txt: &str) -> Option<TelaToque> {
    let mut candidatos: Vec<(String, String, u32, u32)> = Vec::new();
    let mut atual: Option<(String, String, Option<u32>, Option<u32>)> = None;
    fn fechar(a: Option<(String, String, Option<u32>, Option<u32>)>, c: &mut Vec<(String, String, u32, u32)>) {
        if let Some((d, n, Some(x), Some(y))) = a {
            if x > 0 && y > 0 {
                c.push((d, n, x, y));
            }
        }
    }
    for l in txt.lines() {
        let t = l.trim();
        if let Some(r) = t.strip_prefix("add device") {
            fechar(atual.take(), &mut candidatos);
            let disp = r.split_once(':').map(|(_, p)| p.trim().to_string()).unwrap_or_default();
            atual = Some((disp, String::new(), None, None));
        } else if let Some(a) = atual.as_mut() {
            if let Some(n) = t.strip_prefix("name:") {
                a.1 = n.trim().trim_matches('"').to_lowercase();
            } else if t.contains("ABS_MT_POSITION_X") {
                a.2 = max_de(t);
            } else if t.contains("ABS_MT_POSITION_Y") {
                a.3 = max_de(t);
            }
        }
    }
    fechar(atual.take(), &mut candidatos);
    candidatos.retain(|(d, ..)| {
        d.strip_prefix("/dev/input/event").map(|n| !n.is_empty() && n.chars().all(|c| c.is_ascii_digit())).unwrap_or(false)
    });
    let e = candidatos.iter().find(|c| c.1.contains("touchscreen")).or_else(|| candidatos.first())?;
    Some(TelaToque { dispositivo: e.0.clone(), max_x: e.2, max_y: e.3 })
}

/// Célula da grade 6 colunas x 12 linhas (0..71), na orientação natural (retrato) da tela.
pub fn celula(x: u32, y: u32, max_x: u32, max_y: u32) -> u16 {
    let col = (x as u64 * COLUNAS as u64 / (max_x as u64 + 1)).min(COLUNAS as u64 - 1);
    let lin = (y as u64 * LINHAS as u64 / (max_y as u64 + 1)).min(LINHAS as u64 - 1);
    (lin * COLUNAS as u64 + col) as u16
}

#[derive(Debug, Clone, PartialEq)]
pub struct Gesto {
    pub celula: u16,
    pub tipo: &'static str,
}

#[derive(Debug, PartialEq)]
pub enum Passo {
    Nada,
    Inicio,
    Fim(Gesto),
}

/// Máquina de estados das linhas do `getevent -l(t)`; acompanha só o 1º dedo.
pub struct Rastreador {
    max_x: u32,
    max_y: u32,
    x: Option<u32>,
    y: Option<u32>,
    slot: u32,
    slot_principal: Option<u32>,
    pressionado: bool,
    soltou: bool,
    inicio: Option<(u32, u32, u64)>,
    desloc_max: f64,
}

fn hex_ou_dec(v: &str) -> Option<u32> {
    u32::from_str_radix(v, 16).ok().or_else(|| v.parse().ok())
}

impl Rastreador {
    pub fn novo(tela: &TelaToque) -> Self {
        Rastreador {
            max_x: tela.max_x.max(1),
            max_y: tela.max_y.max(1),
            x: None,
            y: None,
            slot: 0,
            slot_principal: None,
            pressionado: false,
            soltou: false,
            inicio: None,
            desloc_max: 0.0,
        }
    }

    fn slot_ok(&self) -> bool {
        self.slot_principal.map(|s| s == self.slot).unwrap_or(true)
    }

    fn atualizar_desloc(&mut self) {
        if let (Some((x0, y0, _)), Some(x), Some(y)) = (self.inicio, self.x, self.y) {
            let dx = (x as f64 - x0 as f64) / self.max_x as f64;
            let dy = (y as f64 - y0 as f64) / self.max_y as f64;
            self.desloc_max = self.desloc_max.max((dx * dx + dy * dy).sqrt());
        }
    }

    pub fn linha(&mut self, l: &str, agora_ms: u64) -> Passo {
        let mut resto = l.trim();
        let mut t = agora_ms;
        if let Some(r) = resto.strip_prefix('[') {
            if let Some((ts, depois)) = r.split_once(']') {
                if let Ok(s) = ts.trim().parse::<f64>() {
                    t = (s * 1000.0) as u64;
                }
                resto = depois.trim();
            }
        }
        if resto.starts_with('/') {
            if let Some((_, depois)) = resto.split_once(':') {
                resto = depois.trim();
            }
        }
        let mut p = resto.split_whitespace();
        let (Some(tipo), Some(cod), Some(val)) = (p.next(), p.next(), p.next()) else { return Passo::Nada };
        match (tipo, cod) {
            ("EV_ABS", "ABS_MT_SLOT") => {
                if let Some(s) = hex_ou_dec(val) {
                    self.slot = s;
                }
            }
            ("EV_ABS", "ABS_MT_POSITION_X") => {
                if self.slot_ok() {
                    self.x = hex_ou_dec(val).or(self.x);
                }
            }
            ("EV_ABS", "ABS_MT_POSITION_Y") => {
                if self.slot_ok() {
                    self.y = hex_ou_dec(val).or(self.y);
                }
            }
            ("EV_KEY", "BTN_TOUCH") => {
                if val == "DOWN" {
                    self.pressionado = true;
                    self.soltou = false;
                    self.inicio = None;
                    self.desloc_max = 0.0;
                    self.slot_principal = Some(self.slot);
                } else if val == "UP" {
                    self.soltou = true;
                }
            }
            ("EV_SYN", "SYN_REPORT") => return self.fechar_quadro(t),
            _ => {}
        }
        Passo::Nada
    }

    fn fechar_quadro(&mut self, t: u64) -> Passo {
        if self.soltou {
            self.atualizar_desloc();
            self.soltou = false;
            self.pressionado = false;
            self.slot_principal = None;
            let inicio = self.inicio.take().or_else(|| match (self.x, self.y) {
                (Some(x), Some(y)) => Some((x, y, t)),
                _ => None,
            });
            let Some((x0, y0, t0)) = inicio else { return Passo::Nada };
            let dur = t.saturating_sub(t0);
            let tipo = if self.desloc_max > 0.04 {
                "deslize"
            } else if dur >= 500 {
                "toque_longo"
            } else {
                "toque"
            };
            return Passo::Fim(Gesto { celula: celula(x0, y0, self.max_x, self.max_y), tipo });
        }
        if self.pressionado {
            match (self.inicio, self.x, self.y) {
                (None, Some(x), Some(y)) => {
                    self.inicio = Some((x, y, t));
                    return Passo::Inicio;
                }
                (Some(_), _, _) => self.atualizar_desloc(),
                _ => {}
            }
        }
        Passo::Nada
    }
}

/// Estado da tela (lido sob demanda).
#[derive(Debug, Default, Clone, PartialEq)]
pub struct Estado {
    pub teclado: Option<bool>,
    pub bloqueio: Option<bool>,
    pub app: Option<String>,
    pub quando: Option<Instant>,
}

fn campo<'a>(txt: &'a str, chave: &str) -> Option<&'a str> {
    let i = txt.find(chave)? + chave.len();
    let resto = &txt[i..];
    let fim = resto.find(|c: char| c == ',' || c == '}' || c.is_whitespace()).unwrap_or(resto.len());
    Some(&resto[..fim])
}

fn app_da_janela(r: &str) -> Option<String> {
    let dentro = r.trim().strip_prefix("Window{")?.split('}').next()?;
    let alvo = dentro.splitn(3, ' ').nth(2)?.trim();
    let pacote = alvo.split('/').next()?.trim();
    let parece = !pacote.is_empty() && pacote.contains('.') && pacote.chars().all(|c| c.is_ascii_alphanumeric() || c == '.' || c == '_');
    Some(if parece { pacote.chars().take(40).collect() } else { "sistema".to_string() })
}

/// Saída do SCRIPT_ESTADO -> estado (sem a hora). Igual ao parse_estado do PC (sem a tela: tocou = tela acesa).
pub fn parse_estado(txt: &str) -> Estado {
    let mut e = Estado::default();
    let a = campo(txt, "mInputShown=").map(|v| v == "true");
    let b = campo(txt, "mIsInputViewShown=").map(|v| v == "true");
    e.teclado = match (a, b) {
        (None, None) => None,
        _ => Some(a == Some(true) || b == Some(true)),
    };
    let mut foco = false;
    for l in txt.lines() {
        let t = l.trim();
        if !foco {
            if let Some(r) = t.strip_prefix("mCurrentFocus=") {
                foco = true;
                e.app = app_da_janela(r);
            }
        }
        for chave in ["isKeyguardShowing=", "mDreamingLockscreen="] {
            if let Some(v) = campo(t, chave) {
                e.bloqueio = Some(e.bloqueio.unwrap_or(false) || v == "true");
            }
        }
    }
    e
}

/// O toque pode ser gravado? O app só se o estado é recente, sem bloqueio e sem teclado. Desconhecido = descarta.
pub fn decidir(e: &Estado, agora: Instant) -> Option<String> {
    let recente = e.quando.map(|q| agora.saturating_duration_since(q) <= ESTADO_MAX).unwrap_or(false);
    (recente && e.bloqueio == Some(false) && e.teclado == Some(false)).then(|| e.app.clone()).flatten()
}

/// O que se acumulou desde a última gravação no spool.
#[derive(Default, Debug)]
pub struct Placar {
    pub toques: HashMap<(String, u16, &'static str), u32>,
    pub descartados: u32,
}

impl Placar {
    pub fn tirar(&mut self) -> Placar {
        std::mem::take(self)
    }
}

/// Junta um gesto ao placar, com as mesmas duas conferências do PC (no início e no fim do gesto).
pub fn contar(p: &mut Placar, ok_inicio: Option<bool>, e: &Estado, agora: Instant, g: &Gesto) {
    match decidir(e, agora) {
        Some(app) if ok_inicio.unwrap_or(false) => *p.toques.entry((app, g.celula, g.tipo)).or_default() += 1,
        _ => p.descartados += 1,
    }
}

/// As janelas do PC duram 60 s (`timeout 60 getevent`). Um `getevent` mais velho que isso é VAZAMENTO (o `timeout`
/// morreu com a sessão do adb, 08/12: um ficou 35 min) e não conta como "PC capturando".
const JANELA_PC_MAX_S: f64 = 90.0;

/// Idade do processo em segundos (starttime do /proc/PID/stat, campo 22, em ticks de 1/100 s).
fn idade_s(dir: &std::path::Path, uptime: Option<f64>) -> Option<f64> {
    let st = std::fs::read_to_string(dir.join("stat")).ok()?;
    let resto = &st[st.rfind(')')? + 2..];
    let inicio: f64 = resto.split_whitespace().nth(19)?.parse().ok()?;
    Some(uptime? - inicio / 100.0)
}

/// Alguém além de nós está rodando `getevent` (o PC ao vivo)? Olha o argv[0] de cada processo (nunca o texto todo:
/// o próprio comando de quem procura contém a palavra).
pub fn outro_getevent(meu: Option<u32>) -> bool {
    let Ok(d) = std::fs::read_dir("/proc") else { return false };
    let uptime = std::fs::read_to_string("/proc/uptime").ok().and_then(|t| t.split_whitespace().next()?.parse::<f64>().ok());
    for e in d.flatten() {
        let nome = e.file_name();
        let Some(pid) = nome.to_str().and_then(|s| s.parse::<u32>().ok()) else { continue };
        if Some(pid) == meu {
            continue;
        }
        let Ok(c) = std::fs::read(e.path().join("cmdline")) else { continue };
        let arg0 = c.split(|b| *b == 0).next().unwrap_or(&[]);
        let base = arg0.rsplit(|b| *b == b'/').next().unwrap_or(&[]);
        if base == b"getevent" && idade_s(&e.path(), uptime).map_or(true, |i| i < JANELA_PC_MAX_S) {
            return true;
        }
    }
    false
}

fn rodar(script: &str) -> String {
    Command::new("/system/bin/sh")
        .args(["-c", script])
        .stdin(Stdio::null())
        .stderr(Stdio::null())
        .output()
        .map(|o| String::from_utf8_lossy(&o.stdout).into_owned())
        .unwrap_or_default()
}

fn ler_estado() -> Estado {
    let mut e = parse_estado(&rodar(SCRIPT_ESTADO));
    e.quando = Some(Instant::now());
    e
}

/// Thread residente: acha a tela de toque, lê o `getevent -lt` e enche o placar. Nunca derruba o vigia.
pub fn iniciar(placar: Arc<Mutex<Placar>>) {
    let _ = std::thread::Builder::new().name("a12m-toques".into()).spawn(move || {
        let tela = loop {
            if let Some(t) = parse_getevent_pl(&rodar("getevent -pl")) {
                break t;
            }
            std::thread::sleep(Duration::from_secs(300));
        };
        loop {
            if outro_getevent(None) {
                std::thread::sleep(CONFERE_PC);
                continue;
            }
            std::thread::sleep(Duration::from_secs(5));
            if outro_getevent(None) {
                continue;
            }
            let Ok(mut filho) = Command::new("/system/bin/getevent")
                .args(["-lt", tela.dispositivo.as_str()])
                .stdin(Stdio::null())
                .stdout(Stdio::piped())
                .stderr(Stdio::null())
                .spawn()
            else {
                std::thread::sleep(Duration::from_secs(60));
                continue;
            };
            let meu = filho.id();
            let Some(saida) = filho.stdout.take() else {
                let _ = filho.kill();
                let _ = filho.wait();
                std::thread::sleep(Duration::from_secs(60));
                continue;
            };
            let (tx, rx) = mpsc::sync_channel::<String>(2048);
            let _ = std::thread::Builder::new().name("a12m-getevent".into()).spawn(move || {
                for l in BufReader::new(saida).lines() {
                    let Ok(l) = l else { break };
                    if l.len() <= 200 && tx.send(l).is_err() {
                        break;
                    }
                }
            });
            let mut r = Rastreador::novo(&tela);
            let mut est = Estado::default();
            let mut ok_inicio: Option<bool> = None;
            let inicio = Instant::now();
            let mut conferido = Instant::now();
            loop {
                match rx.recv_timeout(Duration::from_secs(1)) {
                    Ok(l) => {
                        let agora_ms = inicio.elapsed().as_millis() as u64;
                        match r.linha(&l, agora_ms) {
                            Passo::Nada => {}
                            Passo::Inicio => {
                                if est.quando.map_or(true, |q| q.elapsed() > REFRESCO) {
                                    est = ler_estado();
                                }
                                ok_inicio = Some(decidir(&est, Instant::now()).is_some());
                            }
                            Passo::Fim(g) => {
                                if est.quando.map_or(true, |q| q.elapsed() > ESTADO_MAX) {
                                    est = ler_estado();
                                }
                                if let Ok(mut p) = placar.lock() {
                                    contar(&mut p, ok_inicio.take(), &est, Instant::now(), &g);
                                }
                            }
                        }
                    }
                    Err(mpsc::RecvTimeoutError::Timeout) => {}
                    Err(mpsc::RecvTimeoutError::Disconnected) => break,
                }
                if conferido.elapsed() >= CONFERE_PC {
                    conferido = Instant::now();
                    if outro_getevent(Some(meu)) {
                        break; // o PC começou a capturar ao vivo: ele conta, nós paramos
                    }
                }
            }
            let _ = filho.kill();
            let _ = filho.wait();
            std::thread::sleep(Duration::from_secs(2));
        }
    });
}

#[cfg(test)]
mod testes {
    use super::*;

    const PL: &str = "add device 1: /dev/input/event0\n  name:     \"meta_event\"\nadd device 2: /dev/input/event3\n  name:     \"sec_touchscreen\"\n  events:\n    ABS (0003): ABS_MT_POSITION_X     : value 0, min 0, max 719, fuzz 0, flat 0, resolution 0\n                ABS_MT_POSITION_Y     : value 0, min 0, max 1599, fuzz 0, flat 0, resolution 0\nadd device 3: /dev/input/event4\n  name:     \"sec_touchproximity\"\n";

    fn tela() -> TelaToque {
        parse_getevent_pl(PL).unwrap()
    }

    fn gesto(r: &mut Rastreador, x: u32, y: u32, t0: f64, t1: f64, x1: u32) -> Vec<Passo> {
        let mut v = Vec::new();
        for l in [
            format!("[{t0:.6}] EV_ABS       ABS_MT_SLOT          00000000"),
            format!("[{t0:.6}] EV_ABS       ABS_MT_POSITION_X    {x:08x}"),
            format!("[{t0:.6}] EV_ABS       ABS_MT_POSITION_Y    {y:08x}"),
            format!("[{t0:.6}] EV_KEY       BTN_TOUCH            DOWN"),
            format!("[{t0:.6}] EV_SYN       SYN_REPORT           00000000"),
            format!("[{t1:.6}] EV_ABS       ABS_MT_POSITION_X    {x1:08x}"),
            format!("[{t1:.6}] EV_SYN       SYN_REPORT           00000000"),
            format!("[{t1:.6}] EV_KEY       BTN_TOUCH            UP"),
            format!("[{t1:.6}] EV_SYN       SYN_REPORT           00000000"),
        ] {
            let p = r.linha(&l, 0);
            if p != Passo::Nada {
                v.push(p);
            }
        }
        v
    }

    #[test]
    fn acha_a_tela_de_toque_do_a12() {
        assert_eq!(tela(), TelaToque { dispositivo: "/dev/input/event3".into(), max_x: 719, max_y: 1599 });
        assert_eq!(parse_getevent_pl("add device 1: /dev/input/event0;reboot\n name: \"touchscreen\"\n ABS_MT_POSITION_X : max 9,\n ABS_MT_POSITION_Y : max 9,\n"), None, "caminho estranho nao vai ao shell");
    }

    #[test]
    fn toque_curto_longo_e_deslize_viram_celula_sem_coordenada() {
        let mut r = Rastreador::novo(&tela());
        assert_eq!(gesto(&mut r, 10, 10, 1.0, 1.1, 10), vec![Passo::Inicio, Passo::Fim(Gesto { celula: 0, tipo: "toque" })]);
        assert_eq!(gesto(&mut r, 719, 1599, 2.0, 2.8, 719)[1], Passo::Fim(Gesto { celula: 71, tipo: "toque_longo" }));
        assert_eq!(gesto(&mut r, 100, 800, 3.0, 3.2, 600)[1], Passo::Fim(Gesto { celula: 36, tipo: "deslize" }));
    }

    #[test]
    fn teclado_bloqueio_ou_estado_velho_descartam() {
        let txt = "    mInputShown=false\n  mCurrentFocus=Window{4a1 u0 com.whatsapp.w4b/com.whatsapp.HomeActivity}\n    isKeyguardShowing=false\n";
        let agora = Instant::now();
        let mut e = parse_estado(txt);
        assert_eq!((e.teclado, e.bloqueio, e.app.as_deref()), (Some(false), Some(false), Some("com.whatsapp.w4b")));
        assert_eq!(decidir(&e, agora), None, "sem hora = desconhecido = descarta");
        e.quando = Some(agora);
        assert_eq!(decidir(&e, agora).as_deref(), Some("com.whatsapp.w4b"));
        assert_eq!(decidir(&e, agora + Duration::from_secs(7)), None, "estado velho");
        let mut tec = parse_estado(&txt.replace("mInputShown=false", "mInputShown=true"));
        tec.quando = Some(agora);
        assert_eq!(decidir(&tec, agora), None, "teclado aberto: senha");
        let mut blq = parse_estado(&txt.replace("isKeyguardShowing=false", "isKeyguardShowing=true"));
        blq.quando = Some(agora);
        assert_eq!(decidir(&blq, agora), None, "tela de bloqueio: PIN");
        let mut sis = parse_estado("mInputShown=false\nmCurrentFocus=Window{1 u0 NotificationShade}\nisKeyguardShowing=false\n");
        sis.quando = Some(agora);
        assert_eq!(decidir(&sis, agora).as_deref(), Some("sistema"), "janela sem cara de pacote: nome do sistema, sem titulo");
    }

    #[test]
    fn idade_do_processo_pelo_proc() {
        let up = std::fs::read_to_string("/proc/uptime").ok().and_then(|t| t.split_whitespace().next()?.parse::<f64>().ok());
        let i = idade_s(std::path::Path::new("/proc/self"), up).expect("idade do proprio processo");
        assert!((0.0..60.0).contains(&i), "o teste acabou de nascer: {i}");
        assert!(idade_s(std::path::Path::new("/proc/nao-existe"), up).is_none());
    }

    #[test]
    fn placar_confere_no_inicio_e_no_fim() {
        let agora = Instant::now();
        let mut e = parse_estado("mInputShown=false\nmCurrentFocus=Window{1 u0 app.lawnchair/app.lawnchair.Launcher}\nisKeyguardShowing=false\n");
        e.quando = Some(agora);
        let g = Gesto { celula: 5, tipo: "toque" };
        let mut p = Placar::default();
        contar(&mut p, Some(true), &e, agora, &g);
        contar(&mut p, Some(true), &e, agora, &g);
        contar(&mut p, Some(false), &e, agora, &g); // no início estava bloqueado
        contar(&mut p, None, &e, agora, &g); // começo não conferido
        assert_eq!(p.toques.get(&("app.lawnchair".to_string(), 5, "toque")), Some(&2));
        assert_eq!(p.descartados, 2);
        let tirado = p.tirar();
        assert_eq!(tirado.descartados, 2);
        assert!(p.toques.is_empty() && p.descartados == 0);
    }
}
