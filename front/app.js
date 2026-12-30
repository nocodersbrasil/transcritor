// Peça: FRONT. Faz a tela funcionar e conversa com o back.
"use strict";

const $ = (id) => document.getElementById(id);
const EM_ANDAMENTO = ["recebendo", "baixando_modelo", "preparando_audio", "transcrevendo"];
const TITULOS = {
  recebendo: "Recebendo o arquivo",
  baixando_modelo: "Baixando esta qualidade",
  preparando_audio: "Preparando o áudio",
  transcrevendo: "Transcrevendo",
};
const VIDEO = /\.(mp4|mov|mkv|avi|webm)$/i;
const AUDIO = /\.(mp3|wav|m4a|aac|ogg|opus|flac|wma)$/i;

const SITUACOES = { pronto: "Pronta", erro: "Erro", cancelada: "Cancelada", interrompida: "Interrompida" };
const QUALIDADES = { rapida: "Rápida", melhor: "Melhor" };

let parte = "nova";          // onde o usuário está: "nova", "historico" ou "item" (um texto do histórico)
let telaNova = "enviar";     // o que a parte "nova" mostra: enviar, andamento ou resultado
let aberta = null;           // transcrição que está na tela de resultado
let arquivo = null;
let envio = null;            // envio em curso do navegador para o app
let etapaAnterior = null;
let faltaBaixar = {};         // tamanho do modelo de cada qualidade ainda não baixada
let temFFmpeg = true;
let desligado = false;
let semResposta = 0;         // quantas vezes seguidas o app não respondeu

// ---------- Ajudantes ----------

function mostrar(tela) {
  if (tela !== undefined) telaNova = tela;
  const visivel = { nova: telaNova, historico: "historico", item: "resultado" }[parte];
  for (const nome of ["enviar", "andamento", "resultado", "historico"]) {
    $("tela-" + nome).hidden = nome !== visivel;
  }
  $("aba-nova").setAttribute("aria-current", parte === "nova");
  $("aba-historico").setAttribute("aria-current", parte !== "nova");
}

function avisar(texto, erro = true) {
  $("aviso").textContent = texto || "";
  $("aviso").classList.toggle("erro", erro);
  $("aviso").hidden = !texto;
  if (texto) window.scrollTo(0, 0);
}

function relogio(segundos) {
  const s = Math.round(segundos);
  const min = String(Math.floor(s / 60) % 60);
  const resto = String(s % 60).padStart(2, "0");
  return s >= 3600 ? `${Math.floor(s / 3600)}:${min.padStart(2, "0")}:${resto}` : `${min}:${resto}`;
}

function tamanho(bytes) {
  if (bytes < 100 * 1024) return "menos de 0,1 MB";
  const [valor, unidade] = bytes >= 1024 ** 3 ? [bytes / 1024 ** 3, "GB"] : [bytes / 1024 ** 2, "MB"];
  return valor.toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " " + unidade;
}

async function pedir(endereco, metodo = "GET") {
  const resposta = await fetch(endereco, { method: metodo, headers: { "X-Transcritor": "1" } });
  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    throw new Error(dados.mensagem || "O Transcritor teve um problema. "
      + "Feche a janela preta, abra o abrir.bat e tente de novo.");
  }
  return dados;
}

// ---------- 1. Enviar ----------

function limparEscolha() {
  arquivo = null;
  $("arquivo").value = "";
  $("soltar-titulo").textContent = "Arraste o vídeo ou áudio para cá";
  $("soltar-detalhe").textContent = "ou clique para escolher no computador";
  $("transcrever").disabled = true;
}

function escolher(arquivos) {
  if (!arquivos.length) return;
  limparEscolha();
  if (arquivos.length > 1) return avisar("Você soltou mais de um arquivo. Envie um por vez.");
  const novo = arquivos[0];
  if (!VIDEO.test(novo.name) && !AUDIO.test(novo.name)) {
    return avisar("Este tipo de arquivo não é aceito. Use um vídeo MP4, MOV, MKV, AVI ou WEBM, "
      + "ou um áudio MP3, WAV, M4A, AAC, OGG, OPUS, FLAC ou WMA.");
  }
  if (VIDEO.test(novo.name) && !temFFmpeg) {
    return avisar("Para transcrever vídeos falta o FFmpeg, o programa que separa o som da imagem. "
      + "Feche o Transcritor, abra o instalar.bat e responda S quando ele perguntar do FFmpeg. "
      + "Enquanto isso, os áudios continuam funcionando.");
  }
  if (!novo.size) return avisar("Este arquivo está vazio. Talvez a cópia dele não tenha terminado. Confira e escolha outro.");
  if (novo.size > 4 * 1024 ** 3) {
    return avisar("Este arquivo passa de 4 GB, o limite do Transcritor. "
      + "Divida em partes menores ou salve o vídeo com qualidade de imagem mais baixa.");
  }
  avisar("");
  arquivo = novo;
  $("soltar-titulo").textContent = novo.name;
  $("soltar-detalhe").textContent = tamanho(novo.size) + ". Clique para trocar.";
  $("transcrever").disabled = false;
}

function qualidade() {
  return document.querySelector("input[name=qualidade]:checked").value;
}

function mostrarAvisoDeDownload() {
  const bytes = faltaBaixar[qualidade()];
  $("aviso-download").hidden = !bytes;
  if (bytes) $("tamanho-download").textContent = tamanho(bytes);
  $("transcrever").textContent = bytes ? `Baixar ${tamanho(bytes)} e transcrever` : "Transcrever";
}

$("arquivo").addEventListener("change", (e) => escolher([...e.target.files]));
document.querySelectorAll("input[name=qualidade]").forEach((o) =>
  o.addEventListener("change", mostrarAvisoDeDownload));

// Soltar o arquivo em qualquer lugar da tela funciona.
window.addEventListener("dragover", (e) => {
  e.preventDefault();
  $("soltar").classList.add("por-cima");
});
window.addEventListener("dragleave", (e) => {
  if (!e.relatedTarget) $("soltar").classList.remove("por-cima");
});
window.addEventListener("drop", (e) => {
  e.preventDefault();
  $("soltar").classList.remove("por-cima");
  if (!$("tela-enviar").hidden) escolher([...e.dataTransfer.files]);
});

$("tela-enviar").addEventListener("submit", (e) => {
  e.preventDefault();
  if (!arquivo || envio) return;
  avisar("");
  const parametros = new URLSearchParams({ nome: arquivo.name, qualidade: qualidade() });
  const inicio = Date.now();
  mostrarAndamento({ etapa: "recebendo", nome: arquivo.name, porcento: 0, decorrido: 0 });

  envio = new XMLHttpRequest();
  envio.open("POST", "/api/transcricoes?" + parametros);
  envio.setRequestHeader("X-Transcritor", "1");
  envio.setRequestHeader("Content-Type", "application/octet-stream");
  envio.upload.onprogress = (p) => {
    mostrarAndamento({ etapa: "recebendo", nome: arquivo.name,
      porcento: Math.floor(100 * p.loaded / p.total), decorrido: (Date.now() - inicio) / 1000 });
  };
  envio.onload = () => {
    const { status, responseText } = envio;
    envio = null;
    etapaAnterior = "recebendo";
    if (status !== 200) {
      mostrar("enviar");
      let mensagem = "O arquivo não foi recebido. Confira se há espaço livre no disco e envie de novo.";
      try { mensagem = JSON.parse(responseText).mensagem || mensagem; } catch { /* resposta sem texto */ }
      avisar(mensagem);
      etapaAnterior = null;
    } else {
      acompanhar();
    }
  };
  envio.onerror = () => { envio = null; mostrar("enviar"); acompanhar(); };
  envio.send(arquivo);
});

// ---------- 2. Andamento ----------

function mostrarAndamento(tarefa) {
  const comMedida = typeof tarefa.porcento === "number";
  mostrar("andamento");
  $("andamento-nome").textContent = tarefa.nome;
  if ($("andamento-titulo").textContent !== TITULOS[tarefa.etapa]) {
    $("andamento-titulo").textContent = TITULOS[tarefa.etapa];
  }
  $("barra").classList.toggle("sem-medida", !comMedida);
  $("barra-cheia").style.width = comMedida ? tarefa.porcento + "%" : "";
  if (comMedida) $("barra").setAttribute("aria-valuenow", tarefa.porcento);
  else $("barra").removeAttribute("aria-valuenow");

  let detalhe = comMedida ? tarefa.porcento + "%" : "Isso leva alguns segundos";
  if (tarefa.etapa === "baixando_modelo") {
    detalhe += ` (${tamanho(tarefa.baixado)} de ${tamanho(tarefa.total)})`;
  }
  $("andamento-detalhe").textContent = detalhe;
  $("andamento-tempo").textContent = relogio(tarefa.decorrido);

  const ordem = ["baixando_modelo", "preparando_audio", "transcrevendo"];
  const agora = ordem.indexOf(tarefa.etapa);
  $("passos").querySelectorAll("li").forEach((item) => {
    const posicao = ordem.indexOf(item.dataset.etapa);
    if (posicao === 0) item.hidden = tarefa.etapa !== "baixando_modelo" && !tarefa.baixou_modelo;
    item.className = posicao === agora ? "agora" : posicao < agora ? "feito" : "";
  });
}

$("cancelar").addEventListener("click", () => {
  $("confirmar-texto").textContent = etapaAnterior === "baixando_modelo"
    ? "O que já foi baixado fica guardado para a próxima vez."
    : "O que já foi transcrito será perdido. No histórico, ela aparece como cancelada. O seu arquivo original continua no lugar.";
  $("confirmar").showModal();
});
$("confirmar-nao").addEventListener("click", () => $("confirmar").close());
$("confirmar-sim").addEventListener("click", async () => {
  $("confirmar-sim").disabled = true;
  try {
    const estavaEnviando = envio !== null;
    if (estavaEnviando) {
      envio.abort();
      envio = null;
    }
    const { cancelou } = await pedir("/api/cancelar", "POST");
    if (!cancelou && estavaEnviando) {
      // O app nem chegou a receber o arquivo: volta direto para a tela de envio.
      await pedir("/api/limpar", "POST");
      etapaAnterior = "nenhuma";
      mostrar("enviar");
      avisar("Transcrição cancelada. Você já pode enviar outro arquivo.", false);
    }
  } catch { /* o acompanhamento mostra se o app foi fechado */ }
  $("confirmar-sim").disabled = false;
  $("confirmar").close();
  acompanhar();
});

// ---------- 3. Resultado ----------

function quando(data) {
  const [dia, hora] = data.split(" ");
  return dia.split("-").reverse().join("/") + " às " + hora.slice(0, 5);
}

async function preencherResultado(codigo) {
  const dados = await pedir("/api/transcricoes/" + codigo);
  aberta = dados;
  const doHistorico = parte === "item";
  $("voltar").hidden = !doHistorico;
  $("outro").hidden = doHistorico;
  $("excluir").hidden = !doHistorico;
  $("resultado-titulo").textContent = doHistorico ? dados.nome : "Pronto";
  $("resultado-nome").textContent = doHistorico ? "" : dados.nome;
  $("resultado-dados").textContent = `Duração: ${relogio(dados.duracao_seg)}. `
    + `Qualidade: ${QUALIDADES[dados.qualidade]}. `
    + (doHistorico ? quando(dados.criado_em) + "." : "Texto salvo no histórico, neste computador.");
  for (const formato of ["txt", "srt"]) $("baixar-" + formato).href = `/api/transcricoes/${codigo}/${formato}`;
  $("texto").replaceChildren(...dados.paragrafos.map((paragrafo) => {
    const p = document.createElement("p");
    p.textContent = paragrafo;
    return p;
  }));
  $("copiar").textContent = "Copiar texto";
  $("texto").scrollTop = 0;
}

$("copiar").addEventListener("click", async () => {
  const texto = [...$("texto").children].map((p) => p.textContent).join("\n\n");
  let copiou = true;
  try {
    await navigator.clipboard.writeText(texto);
  } catch {
    // Alguns navegadores recusam o jeito novo de copiar: seleciona o texto e usa o antigo.
    getSelection().selectAllChildren($("texto"));
    copiou = document.execCommand("copy");
  }
  if (!copiou) return avisar("O texto está selecionado. Aperte Ctrl+C para copiar.", false);
  $("copiar").textContent = "Copiado";
  setTimeout(() => { $("copiar").textContent = "Copiar texto"; }, 4000);
});

async function irParaNova() {
  parte = "nova";
  avisar("");
  // O texto pronto já está no histórico: a aba volta livre para outro arquivo.
  if (telaNova === "resultado") {
    telaNova = "enviar";
    await pedir("/api/limpar", "POST").catch(() => {});
  }
  mostrar();
  acompanhar();
}

$("outro").addEventListener("click", irParaNova);
$("aba-nova").addEventListener("click", irParaNova);

// ---------- 4. Histórico ----------

let espera = null;           // tempo entre digitar e buscar
let pedidoDaLista = 0;       // para ignorar a resposta de uma busca que já mudou
let quantosNaLista = 0;
let paraExcluir = null;

function elemento(tipo, classe, texto = "") {
  const novo = document.createElement(tipo);
  novo.className = classe;
  novo.textContent = texto;
  return novo;
}

function comDestaque(tipo, classe, pedacos) {
  const novo = elemento(tipo, classe);
  novo.append(...pedacos.map(([texto, achado]) => (achado ? elemento("mark", "", texto) : texto)));
  return novo;
}

function linhaDoHistorico(item) {
  const linha = elemento("li", "item");
  const nome = item.nome.map(([texto]) => texto).join("");
  const dados = elemento("div", "item-dados");
  const titulo = comDestaque(item.status === "pronto" ? "button" : "strong", "item-nome", item.nome);
  if (item.status === "pronto") {
    titulo.type = "button";
    titulo.addEventListener("click", () => abrirItem(item.id));
  }
  const duracao = item.duracao_seg ? relogio(item.duracao_seg) : "duração desconhecida";
  dados.append(titulo, elemento("div", "dica",
    `${quando(item.criado_em)}  ·  ${duracao}  ·  ${QUALIDADES[item.qualidade]}`));
  if (item.encontrado) dados.append(comDestaque("p", "encontrado", item.encontrado));
  if (item.status === "erro") dados.append(elemento("p", "encontrado", item.mensagem_erro));
  if (item.status === "interrompida") {
    dados.append(elemento("p", "encontrado",
      "O Transcritor foi fechado antes do fim. Para ter o texto, envie o arquivo de novo."));
  }
  const terminou = item.status in SITUACOES;
  linha.append(dados, elemento("span", "situacao " + (terminou ? item.status : "andando"),
    SITUACOES[item.status] || "Em andamento"));
  const excluir = elemento("button", "secundario excluir", "Excluir");
  excluir.type = "button";
  excluir.disabled = !terminou;
  excluir.setAttribute("aria-label", "Excluir " + nome);
  excluir.addEventListener("click", () => perguntarExclusao(item.id, nome));
  linha.append(excluir);
  return linha;
}

async function carregarHistorico(continuar = false) {
  const meu = ++pedidoDaLista;
  const busca = $("busca").value.trim();
  const pular = continuar ? quantosNaLista : 0;
  let dados;
  try {
    dados = await pedir("/api/transcricoes?" + new URLSearchParams({ busca, pular }));
  } catch (erro) {
    if (meu === pedidoDaLista && !(erro instanceof TypeError)) avisar(erro.message);
    return;
  }
  if (meu !== pedidoDaLista) return;
  const linhas = dados.itens.map(linhaDoHistorico);
  if (continuar) $("lista").append(...linhas);
  else $("lista").replaceChildren(...linhas);
  quantosNaLista = pular + linhas.length;
  $("mais").hidden = quantosNaLista >= dados.total;
  const plural = dados.total === 1 ? "transcrição" : "transcrições";
  if (dados.total) $("historico-total").textContent = `${dados.total} ${plural}` + (busca ? " com essa busca" : "");
  else $("historico-total").textContent = busca ? "Nada encontrado. Tente outra palavra." : "O histórico está vazio.";
}

function irParaHistorico() {
  parte = "historico";
  avisar("");
  mostrar();
  carregarHistorico();
}

async function abrirItem(codigo) {
  parte = "item";
  try {
    await preencherResultado(codigo);
    avisar("");
    mostrar();
    window.scrollTo(0, 0);
  } catch (erro) {
    irParaHistorico();
    avisar(erro.message);
  }
}

function perguntarExclusao(codigo, nome) {
  paraExcluir = codigo;
  $("exclusao-nome").textContent = nome;
  $("confirmar-exclusao").showModal();
}

$("aba-historico").addEventListener("click", irParaHistorico);
$("voltar").addEventListener("click", irParaHistorico);
$("mais").addEventListener("click", () => carregarHistorico(true));
$("busca").addEventListener("input", () => {
  clearTimeout(espera);
  espera = setTimeout(carregarHistorico, 200);
});
$("excluir").addEventListener("click", () => perguntarExclusao(aberta.id, aberta.nome));
$("exclusao-nao").addEventListener("click", () => $("confirmar-exclusao").close());
$("exclusao-sim").addEventListener("click", async () => {
  $("confirmar-exclusao").close();
  try {
    await pedir("/api/transcricoes/" + paraExcluir, "DELETE");
    irParaHistorico();
    avisar("Transcrição excluída do histórico. O seu arquivo original continua no lugar.", false);
  } catch (erro) {
    avisar(erro instanceof TypeError ? "O Transcritor não respondeu. Confira se a janela preta está aberta e tente de novo." : erro.message);
  }
});

// ---------- Acompanhamento: pergunta ao back como está ----------

async function acompanhar() {
  if (envio) return;
  let estado;
  try {
    estado = await pedir("/api/estado");
  } catch {
    semResposta += 1;
    if (semResposta < 2 || desligado) return;
    desligado = true;
    etapaAnterior = null;
    if ($("confirmar").open) $("confirmar").close();
    if (!$("tela-andamento").hidden) mostrar(null);
    avisar("O Transcritor foi fechado. Para usar de novo, abra o abrir.bat.");
    return;
  }
  semResposta = 0;
  if (envio) return;
  if (desligado) {
    desligado = false;
    avisar("");
  }
  faltaBaixar = estado.falta_baixar;
  temFFmpeg = estado.ffmpeg;
  $("pasta-historico").textContent = estado.pasta_historico;
  mostrarAvisoDeDownload();

  const tarefa = estado.tarefa;
  const mudou = tarefa.etapa !== etapaAnterior;
  etapaAnterior = tarefa.etapa;
  if (EM_ANDAMENTO.includes(tarefa.etapa)) {
    if (mudou && parte === "nova") avisar("");
    mostrarAndamento(tarefa);
    return;
  }
  if (!mudou) return;
  if (parte === "historico") carregarHistorico();
  if ($("confirmar").open) $("confirmar").close();
  if (tarefa.etapa === "pronto") {
    limparEscolha();
    if (parte === "nova") {
      await preencherResultado(tarefa.transcricao);
      mostrar("resultado");
    } else {
      // Está vendo o histórico: avisa sem tirar da tela o que está sendo lido.
      mostrar("resultado");
      avisar(`"${tarefa.nome}" ficou pronta. O texto está no histórico.`, false);
    }
    return;
  }
  mostrar("enviar");
  if (tarefa.etapa === "erro") avisar(tarefa.mensagem);
  if (tarefa.etapa === "cancelada") avisar("Transcrição cancelada. Você já pode enviar outro arquivo.", false);
  if (tarefa.etapa === "nenhuma") limparEscolha();
}

acompanhar();
setInterval(acompanhar, 1000);
