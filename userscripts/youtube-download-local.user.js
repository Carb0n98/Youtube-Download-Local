// ==UserScript==
// @name         YouTube Downloader Local
// @namespace    http://tampermonkey.net
// @version      4.4
// @description  Downloader local com formatos, qualidade e playlists
// @match        https://www.youtube.com/*
// @match        https://youtube.com/*
// @grant        none
// @run-at       document-idle
// ==/UserScript==

(function () {
    'use strict';

    // ==========================================
    // CONFIGURACOES
    // ==========================================

    const BUTTON_ID = 'btn-baixar-yt';
    const PANEL_ID = 'painel-baixar-yt';
    const AUDIO_ONLY_FORMATS = new Set(['mp3', 'm4a', 'wav']);

    const formatos = [
        ['mp4', 'MP4 - Vídeo'],
        ['mp3', 'MP3 - Áudio'],
        ['avi', 'AVI - Vídeo convertido'],
        ['m4a', 'M4A - Áudio'],
        ['wav', 'WAV - Áudio'],
        ['best', 'Melhor qualidade']
    ];

    const qualidades = [
        ['best', 'Melhor disponível'],
        ['360', '360p'],
        ['480', '480p'],
        ['720', '720p HD'],
        ['1080', '1080p Full HD'],
        ['1440', '1440p 2K'],
        ['2160', '2160p 4K']
    ];

    const escopos = [
        ['video', 'Somente este vídeo'],
        ['playlist', 'Playlist completa']
    ];

    const pastas = [
        ['downloads', 'Downloads'],
        ['videos', 'Vídeos'],
        ['music', 'Músicas'],
        ['custom', 'Escolher outra pasta']
    ];

    let checkTimer = null;

    function agendarVerificacao(delay = 120) {
        if (checkTimer !== null) {
            clearTimeout(checkTimer);
        }
        checkTimer = setTimeout(() => {
            checkTimer = null;
            verificarPagina();
        }, delay);
    }

    // ==========================================
    // CRIAR ELEMENTOS
    // ==========================================

    function criarSelect(id, opcoes, selecionado) {
        const select = document.createElement('select');
        select.id = id;

        select.style.cssText = `
            display: block;
            box-sizing: border-box;
            width: 100%;
            padding: 10px;
            margin-top: 5px;
            background: #383838;
            color: #ffffff;
            border: 1px solid #555555;
            border-radius: 7px;
            font-size: 13px;
            cursor: pointer;
            outline: none;
        `;

        opcoes.forEach(([valor, nome]) => {
            const option = document.createElement('option');
            option.value = valor;
            option.textContent = nome;
            if (valor === selecionado) {
                option.selected = true;
            }
            select.appendChild(option);
        });

        return select;
    }

    function criarInputTexto(id, placeholder) {
        const input = document.createElement('input');
        input.type = 'text';
        input.id = id;
        input.placeholder = placeholder;

        input.style.cssText = `
            display: none;
            box-sizing: border-box;
            width: 100%;
            padding: 9px 10px;
            margin-top: 8px;
            background: #2c2c2c;
            color: #ffffff;
            border: 1px solid #555555;
            border-radius: 7px;
            font-size: 12px;
            outline: none;
        `;

        return input;
    }

    function criarLabel(id, texto, htmlFor) {
        const label = document.createElement('label');
        if (id) {
            label.id = id;
        }
        label.textContent = texto;
        label.htmlFor = htmlFor;

        label.style.cssText = `
            display: block;
            margin-top: 14px;
            color: #ffffff;
            font-size: 13px;
            font-weight: 600;
        `;

        return label;
    }

    // ==========================================
    // CRIAR PAINEL
    // ==========================================

    function criarPainel() {
        const existente = document.getElementById(PANEL_ID);
        if (existente) {
            return existente;
        }

        const painel = document.createElement('div');
        painel.id = PANEL_ID;

        painel.style.cssText = `
            display: none;
            position: fixed;
            width: 270px;
            max-height: 80vh;
            overflow-y: auto;
            padding: 16px;
            box-sizing: border-box;
            background: #212121;
            color: #ffffff;
            border: 1px solid #444444;
            border-radius: 12px;
            z-index: 2147483647;
            box-shadow: 0 5px 25px rgba(0,0,0,0.65);
            font-family: Roboto, Arial, sans-serif;
        `;

        const titulo = document.createElement('div');
        titulo.textContent = 'DOWNLOAD DO YOUTUBE';
        titulo.style.cssText = `
            font-size: 16px;
            font-weight: bold;
            margin-bottom: 4px;
        `;

        const subtitulo = document.createElement('div');
        subtitulo.textContent = 'Configure seu download';
        subtitulo.style.cssText = `
            font-size: 11px;
            color: #aaaaaa;
        `;

        const formato = criarSelect('yt-formato', formatos, 'mp4');
        const qualidade = criarSelect('yt-qualidade', qualidades, '1080');
        const escopo = criarSelect('yt-escopo', escopos, 'video');
        const pasta = criarSelect('yt-pasta', pastas, 'downloads');
        const pastaCustom = criarInputTexto(
            'yt-pasta-custom',
            'Ex.: D:\\Videos\\YouTube ou ~/Videos/YT'
        );

        const labelQualidade = criarLabel('lbl-yt-qualidade', 'Qualidade máxima', qualidade.id);
        const labelPasta = criarLabel('lbl-yt-pasta', 'Salvar em', pasta.id);

        function atualizarEstadoCampos() {
            const somenteAudio = AUDIO_ONLY_FORMATS.has(formato.value);
            labelQualidade.style.display = somenteAudio ? 'none' : 'block';
            qualidade.style.display = somenteAudio ? 'none' : 'block';
            pastaCustom.style.display = pasta.value === 'custom' ? 'block' : 'none';
        }

        formato.addEventListener('change', atualizarEstadoCampos);
        pasta.addEventListener('change', atualizarEstadoCampos);
        atualizarEstadoCampos();

        const iniciar = document.createElement('button');
        iniciar.id = 'yt-iniciar';
        iniciar.type = 'button';
        iniciar.textContent = '⬇ INICIAR DOWNLOAD';

        iniciar.style.cssText = `
            display: block;
            width: 100%;
            margin-top: 18px;
            padding: 12px;
            border: none;
            border-radius: 8px;
            background: #cc0000;
            color: white;
            font-size: 13px;
            font-weight: bold;
            cursor: pointer;
        `;

        iniciar.addEventListener('mouseenter', () => {
            iniciar.style.background = '#e60000';
        });

        iniciar.addEventListener('mouseleave', () => {
            iniciar.style.background = '#cc0000';
        });

        painel.appendChild(titulo);
        painel.appendChild(subtitulo);

        painel.appendChild(criarLabel('lbl-yt-formato', 'Formato', formato.id));
        painel.appendChild(formato);

        painel.appendChild(labelQualidade);
        painel.appendChild(qualidade);

        painel.appendChild(criarLabel('lbl-yt-escopo', 'O que baixar?', escopo.id));
        painel.appendChild(escopo);

        painel.appendChild(labelPasta);
        painel.appendChild(pasta);
        painel.appendChild(pastaCustom);

        painel.appendChild(iniciar);

        iniciar.addEventListener('click', () => {
            const pagina = new URL(window.location.href);
            const videoId = pagina.searchParams.get('v');

            if (!videoId) {
                alert('Não foi possível identificar o vídeo.');
                return;
            }

            const formatoSelecionado = formato.value;
            const qualidadeSelecionada = AUDIO_ONLY_FORMATS.has(formatoSelecionado)
                ? 'best'
                : qualidade.value;
            const escopoSelecionado = escopo.value;
            const pastaSelecionada = pasta.value;
            const caminhoCustom = pastaCustom.value.trim();

            if (
                escopoSelecionado === 'playlist' &&
                !pagina.searchParams.get('list')
            ) {
                alert('Este vídeo não pertence a uma playlist identificável.');
                return;
            }

            if (pastaSelecionada === 'custom' && !caminhoCustom) {
                alert('Informe o caminho da pasta personalizada.');
                pastaCustom.focus();
                return;
            }

            const videoUrl =
                escopoSelecionado === 'playlist'
                    ? pagina.href
                    : 'https://www.youtube.com/watch?v=' + encodeURIComponent(videoId);

            const parametros = new URLSearchParams();
            parametros.set('format', formatoSelecionado);
            parametros.set('quality', qualidadeSelecionada);
            parametros.set('scope', escopoSelecionado);
            parametros.set('folder', pastaSelecionada);
            if (pastaSelecionada === 'custom') {
                parametros.set('custom_folder', caminhoCustom);
            }
            parametros.set('url', videoUrl);

            const protocolo = 'ytdlp://download?' + parametros.toString();

            console.log('[YT Downloader] Enviando:', {
                formato: formatoSelecionado,
                qualidade: qualidadeSelecionada,
                escopo: escopoSelecionado,
                pasta: pastaSelecionada,
                custom_folder: pastaSelecionada === 'custom' ? caminhoCustom : undefined,
                url: videoUrl
            });

            painel.style.display = 'none';
            window.location.href = protocolo;
        });

        painel.addEventListener('click', event => {
            event.stopPropagation();
        });

        document.body.appendChild(painel);
        return painel;
    }

    // ==========================================
    // POSICIONAMENTO DO PAINEL
    // ==========================================

    function fecharPainel() {
        const painel = document.getElementById(PANEL_ID);
        if (painel) {
            painel.style.display = 'none';
        }
    }

    function abrirPainel(botao, painel) {
        if (painel.style.display === 'block') {
            painel.style.display = 'none';
            return;
        }

        const rect = botao.getBoundingClientRect();
        painel.style.display = 'block';

        const largura = painel.offsetWidth;
        const altura = painel.offsetHeight;

        let esquerda = rect.right - largura;
        let topo = rect.bottom + 8;

        esquerda = Math.max(
            10,
            Math.min(esquerda, window.innerWidth - largura - 10)
        );

        if (topo + altura > window.innerHeight - 10) {
            topo = rect.top - altura - 8;
        }

        topo = Math.max(
            10,
            Math.min(topo, window.innerHeight - altura - 10)
        );

        painel.style.left = esquerda + 'px';
        painel.style.top = topo + 'px';
    }

    // ==========================================
    // CRIAR BOTAO
    // ==========================================

    function criarBotao(barra) {
        if (document.getElementById(BUTTON_ID)) {
            return;
        }

        const botao = document.createElement('button');
        botao.id = BUTTON_ID;
        botao.type = 'button';
        botao.textContent = '⬇ Baixar ▾';

        botao.style.cssText = `
            display: inline-flex;
            align-items: center;
            justify-content: center;
            background: #cc0000;
            color: white;
            border: none;
            border-radius: 18px;
            padding: 0 16px;
            height: 36px;
            margin-left: 8px;
            font-size: 14px;
            font-weight: bold;
            cursor: pointer;
            font-family: Roboto, Arial, sans-serif;
            flex-shrink: 0;
            position: relative;
            z-index: 10;
        `;

        const painel = criarPainel();

        botao.addEventListener('click', event => {
            event.preventDefault();
            event.stopPropagation();
            abrirPainel(botao, painel);
        });

        botao.addEventListener('mouseenter', () => {
            botao.style.background = '#e60000';
        });

        botao.addEventListener('mouseleave', () => {
            botao.style.background = '#cc0000';
        });

        barra.appendChild(botao);
    }

    // ==========================================
    // VERIFICAR PAGINA
    // ==========================================

    function verificarPagina() {
        if (window.location.pathname !== '/watch') {
            fecharPainel();
            return;
        }

        const barra =
            document.querySelector('ytd-watch-metadata #top-level-buttons-computed') ||
            document.querySelector('#top-level-buttons-computed');

        if (!barra) {
            return;
        }

        const botao = document.getElementById(BUTTON_ID);
        if (!botao || !botao.isConnected) {
            criarBotao(barra);
        }

        if (!document.getElementById(PANEL_ID)) {
            criarPainel();
        }
    }

    // ==========================================
    // EVENTOS GLOBAIS
    // ==========================================

    document.addEventListener('click', event => {
        const painel = document.getElementById(PANEL_ID);
        const botao = document.getElementById(BUTTON_ID);

        if (!painel || !botao) {
            return;
        }

        if (!painel.contains(event.target) && !botao.contains(event.target)) {
            painel.style.display = 'none';
        }
    });

    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            fecharPainel();
        }
    });

    window.addEventListener('resize', fecharPainel);

    window.addEventListener('scroll', event => {
        const painel = document.getElementById(PANEL_ID);
        if (!painel || painel.style.display !== 'block') {
            return;
        }
        if (event.target instanceof Node && painel.contains(event.target)) {
            return;
        }
        painel.style.display = 'none';
    }, true);

    // ==========================================
    // OBSERVAR NAVEGACAO DO YOUTUBE
    // ==========================================

    const observer = new MutationObserver(() => {
        if (window.location.pathname !== '/watch') {
            return;
        }
        const temBotao = Boolean(document.getElementById(BUTTON_ID)?.isConnected);
        const temBarra = Boolean(
            document.querySelector('ytd-watch-metadata #top-level-buttons-computed') ||
            document.querySelector('#top-level-buttons-computed')
        );
        if (temBarra && !temBotao) {
            agendarVerificacao(80);
        }
    });

    observer.observe(document.documentElement, {
        childList: true,
        subtree: true
    });

    window.addEventListener('yt-navigate-start', fecharPainel);
    window.addEventListener('yt-navigate-finish', () => agendarVerificacao(50));
    window.addEventListener('popstate', () => agendarVerificacao(50));

    verificarPagina();
    console.log('[YT Downloader] Script iniciado - Versão 4.4');
})();