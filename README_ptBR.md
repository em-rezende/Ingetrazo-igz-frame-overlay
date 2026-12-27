# IngeTrazo Frame Overlay

- **Autor:** Ezequiel M. Rezende
- **Data:** 2026-12-26
- **Versão:** 1.1.0
- **Licença:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html)
  (a mesma do IngeTrazo — veja [LICENSE](https://github.com/ingelibre/ingetrazo/blob/main/LICENSE))

![Visão Geral do Frame Overlay](screenshots/igz_frame_overlay.png)

O **Frame Overlay** é um plugin de extensão para o **IngeTrazo** que exibe guias de proporção e resolução em tempo real diretamente sobre a viewport ativa, gerencia cenas salvas por modelo e exporta imagens recortadas de forma limpa, sem interferência de overlays.

## Principais Recursos

* **Overlay de Enquadramento em Tempo Real:** Desenha um quadro de proporção com opacidade de máscara externa ajustável, cor de borda personalizada, guias opcionais da regra dos terços e indicador de resolução e proporção na tela.

* **Modos de Ajuste e Presets:** Inclui predefinições de resolução (HD, Full HD, QHD/2K, 4K UHD, 8K UHD, 16:10, ultrawide, cinema, broadcast, impressão em DPI e formatos sociais), dimensões personalizadas, inversão de largura e altura e os modos **Ajustar**, **Preencher** e **Escala**.

* **Cenas Salvas por Modelo:** Armazena configurações de enquadramento junto ao estado da câmera/viewport por modelo ou documento, permite aplicar ou excluir com facilidade e pode sincronizar nomes de cenas nativas do IngeTrazo.

* **Exportação Recortada Limpa:** Exporta recortes da área enquadrada em PNG ou JPG, permite redimensionar a saída para as dimensões exatas em pixels, valida limites seguros de resolução/pixels, suprime o Frame Overlay durante a captura e oculta temporariamente widgets filhos visíveis (como o `NavCubeOverlay`) para manter as imagens exportadas limpas.

* **Ícones Adaptáveis ao Tema e Localização:** Cada ação usa um único SVG cujas linhas seguem a **Cor da linha dos ícones** (`Icon line colour`) / o tema Claro-Escuro do IngeTrazo (`views.theme.icon_ink()`) e cujas áreas preenchidas seguem a **Cor de destaque** (`Accent colour` via `views.theme.accent_color()`) — não existem mais variantes `_light`. Os ícones são desenhados no tamanho oficial da barra de ferramentas do IngeTrazo (`views.icons.toolbar_icon_px()`: **Small 20 px** (padrão), **Normal 24 px**, **Large 32 px**, **Extra large 40 px**), nítidos na razão de pixels da tela, e são redesenhados quando a preferência ou o tema mudam. Traduções para `en`, `pt-BR`, `es`, `it`, `fr`, `de` e `zh`.

## Estrutura de Diretórios

```text
igz_frame_overlay/
│ __init__.py
│
├───core
│  ├─── limits.py
│  ├─── overlay.py
│  ├─── panel.py
│  ├─── scenes_store.py
│  ├─── world.py
│  └─── __init__.py
│
├───i18n
│  ├─── de.json
│  ├─── en.json
│  ├─── es.json
│  ├─── fr.json
│  ├─── it.json
│  ├─── pt-BR.json
│  └─── zh.json
│
├───tools
│  ├─── export_frame.py
│  ├─── toggle_overlay.py
│  └─── __init__.py
│
└───icons
   ├─── export_crop.svg
   ├─── panel.svg
   └─── toggle_overlay.svg
```

## Visão Geral dos Módulos

* **`__init__.py`:** Ponto de entrada do plugin (`setup(app)`), carregador dinâmico de subpacotes, registro do painel acoplável, itens de menu, criação da barra de ferramentas (`Show Panel`, `Toggle Overlay`, `Export Crop`) com o tamanho de ícone do host e controle de posição/visibilidade da barra.

* **`core/__init__.py`:** Lista compartilhada `DEFAULT_PRESETS`, busca de traduções (`tr()`), carregamento de ícones adaptável ao tema (`load_icon()` + `_SvgThemeEngine`) e os utilitários de tamanho de ícone do host (`toolbar_icon_size()`, `apply_icon_size()`).

* **`core/limits.py`:** Validação de dimensões e quantidade total de pixels (`MIN_WIDTH`, `MIN_HEIGHT`, `MAX_WIDTH`, `MAX_HEIGHT`, `MAX_PIXELS`).

* **`core/overlay.py`:** Configuração `OverlayConfig`, resolução do widget da viewport, cálculo do retângulo de enquadramento (`fit`, `fill`, `scale`), renderização via `QPainter` (`CompositionMode_SourceOver`) e `ViewportOverlayController`.

* **`core/panel.py`:** Interface do painel lateral `FrameOverlayPanel` com seções recolhíveis (**Aspect Ratio & Overlay**, **Saved Scenes**, **Cropped Export** e **Log**), barra de progresso, persistência de estado e ações no menu do cabeçalho.

* **`core/scenes_store.py`:** Estruturas `SavedSceneFrame` e `ScenesStore` para armazenamento de cenas por documento/modelo, captura e restauração de câmera/viewport e sincronização com cenas nativas.

* **`core/world.py`:** Funções leves de acesso à cena e à viewport ativas (`active_scene(app)` e `active_viewport(app)`).

* **`tools/__init__.py`:** Registro (`ALL`) que expõe os módulos de ferramentas disponíveis.

* **`tools/toggle_overlay.py`:** Alterna a visibilidade do overlay na viewport a partir da barra de ferramentas ou do sistema de comandos.

* **`tools/export_frame.py`:** Valida dimensões, solicita o caminho do arquivo de saída, suprime o overlay do plugin e oculta temporariamente widgets filhos visíveis (junto a timers periódicos ativos nesses widgets) durante a captura da viewport, recorta na área do quadro, redimensiona opcionalmente para as dimensões alvo e salva a imagem.

* **`i18n/*.json`:** Dicionários de tradução indexados pelas strings originais em inglês.

* **`icons/*.svg`:** Um SVG adaptável ao tema por ação (painel, alternância do overlay e exportação de recorte), usando `currentColor` nas linhas e `__ACCENT__` nas áreas preenchidas (cada ícone mantém o seu próprio `fill-opacity`); as duas cores são substituídas no momento do desenho a partir de `views.theme`.

## Instalação e Configuração

1. Copie ou vincule a pasta `igz_frame_overlay` para o diretório de plugins do usuário do IngeTrazo
   (**Extensões ▸ Abrir pasta de plugins** cria e abre essa pasta para você):

   * **Windows:** `%APPDATA%\ingetrazo\plugins\igz_frame_overlay`

   * **Linux / macOS:** `~/.local/share/ingetrazo/plugins/igz_frame_overlay` (respeitando `$XDG_DATA_HOME`, quando definido)

2. Verifique se todos os arquivos permanecem nas respectivas subpastas (`core/`, `i18n/`, `tools/`, `icons/`).

3. Inicie ou reinicie o **IngeTrazo**. O plugin registrará automaticamente seu painel, ações de menu e barra de ferramentas.

### Como Usar o Painel e a Barra de Ferramentas

* **Mostrar / Ocultar Painel:** Clique em **Mostrar Painel** (`Show Panel`) na barra de ferramentas do Frame Overlay (ou abra **Enquadramento e Exportação…** no menu) para alternar a visibilidade do painel lateral.

* **Alternar Overlay:** Clique em **Alternar Overlay** (`Toggle Overlay`) na barra de ferramentas, use o menu do cabeçalho (**Mais ações (⋮) → Alternar overlay**) ou marque **Ativar overlay na viewport** dentro de **Proporção e Overlay**.

* **Definir Proporção e Enquadramento:** Escolha uma resolução em **Padrão:** (`Preset:`) ou informe **Medidas:** (`Dimensions:`) personalizadas (use **Inverter largura e altura** para alternar entre horizontal e vertical). Escolha o **Encaixe:** (**Ajustar à viewport**, **Preencher viewport** ou **Escala percentual**), ajuste a **Escala:** (quando usar escala percentual), a opacidade da **Máscara:**, a cor da **Borda:**, **Exibir guias de terços** e **Exibir resolução na tela**.

* **Gerenciar Cenas Salvas:** Digite um nome em **Nome da cena** e clique em **Salvar** para gravar o enquadramento atual e o snapshot de câmera/viewport. Selecione uma cena na lista e clique em **Aplicar** (ou dê duplo clique nela) para restaurar, **Excluir** para remover as cenas selecionadas ou **Sincronizar Cenas** para importar nomes de cenas nativas do IngeTrazo.

* **Exportar Imagem Recortada:** Em **Exportação com Recorte**, escolha **PNG** ou **JPG** em **Formato:** e decida se deseja manter **Redimensionar recorte para medidas exatas** marcado. Clique em **Exportar Recorte** (no painel ou na barra de ferramentas), escolha o arquivo de destino e acompanhe as mensagens no **Log** e na barra de progresso inferior.

## Opções de Configuração

### Limites de Exportação e Dimensões (`core/limits.py`)

| Constante | Padrão | Descrição | 
| ----- | ----- | ----- | 
| `MIN_WIDTH` / `MIN_HEIGHT` | `64` px | Largura e altura mínimas permitidas para exportação. | 
| `MAX_WIDTH` / `MAX_HEIGHT` | `15360` px | Largura e altura máximas permitidas para exportação. | 
| `MAX_PIXELS` | `40_000_000` | Limite máximo de pixels (`largura * altura`) por exportação. | 

### Padrões de Overlay e Painel (`core/overlay.py` e `core/panel.py`)

| Opção | Padrão | Descrição | 
| ----- | ----- | ----- | 
| Overlay ativo | `True` | Define se o overlay de enquadramento é desenhado na viewport. | 
| Dimensões | `1920 × 1080` | Resolução alvo inicial (`Full HD (16:9)`). | 
| Modo de encaixe | `fit` | Modo de posicionamento do quadro (`fit`, `fill` ou `scale`). | 
| Escala percentual | `85` % | Fator de escala do quadro (`10`–`100` %) quando o modo é `scale`. | 
| Opacidade da máscara | `140` | Transparência da máscara externa (`0`–`255`; `0` desativa o escurecimento). | 
| Cor da borda | `#00d4ff` | Cor hexadecimal da borda do quadro e das guias. | 
| Regra dos terços | `True` | Exibe ou oculta a grade de composição `3×3` dentro do quadro. | 
| Rótulo de resolução | `True` | Exibe ou oculta o indicador de resolução e proporção. | 
| Formato de exportação | `png` | Formato de imagem padrão (`png` ou `jpg`). | 
| Redimensionar para medidas exatas | `True` | Redimensiona o recorte capturado da viewport para `largura × altura` exatos. | 

### Configurações Persistidas (`QSettings`)

* **Estado da barra de ferramentas:** `plugins/igz_frame_overlay/toolbar_pos`, `plugins/igz_frame_overlay/toolbar_visible` e `plugins/igz_frame_overlay/toolbar_placed`. Ao carregar, o plugin limpa a área salva, recoloca a barra no topo e reempacota as barras, porque o IngeTrazo às vezes reposiciona toolbars fora do retângulo da janela; mudanças de posição e visibilidade feitas durante a sessão continuam sendo salvas.

* **Estado do painel:** Salvo em `plugins/igz_frame_overlay/panel/*` (dimensões, modo de encaixe, escala, máscara, marcadores, cor da borda, opção de redimensionamento na exportação e estado expandido/recolhido das seções).

* **Cenas salvas:** Armazenadas por modelo/documento via `app.document_data` / `app.set_document_data` quando suportado, e/ou em `plugins/igz_frame_overlay/saved_scenes_by_model/<model_key>`.

* **Último diretório de exportação:** Salvo em `plugins/igz_frame_overlay/last_export_dir`.

## Licença

Copyright © 2026 Ezequiel M. Rezende.

Este plugin é um software livre: você pode redistribuí-lo e/ou modificá-lo sob
os termos da **Licença Pública Geral GNU, versão 3 ou posterior** — a mesma
licença do [IngeTrazo](https://github.com/ingelibre/ingetrazo). Veja
[LICENSE](LICENSE) para o texto completo.