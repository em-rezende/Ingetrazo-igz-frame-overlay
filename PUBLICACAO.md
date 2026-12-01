# Publicação do Frame Overlay

Checklist para publicar uma versão deste plugin no GitHub e no catálogo de
extensões do IngeTrazo
([ingelibre/ingetrazo-extensions](https://github.com/ingelibre/ingetrazo-extensions)),
que alimenta a página https://ingetrazo.com/extensiones.

O catálogo é um **diretório**, não uma loja: o código continua aqui, e a ficha
(`extensions/igz_frame_overlay.toml`) apenas aponta para o arquivo publicado
aqui, com a impressão digital (`sha256`) exata do que vai ser instalado.

## 1. Antes de publicar

- A versão precisa ser a mesma em três lugares:
  - `README.md` (`- **Version:**`) e `README_ptBR.md` (`- **Versão:**`);
  - `igz_frame_overlay/__init__.py` (`VERSION = "..."`) — é o valor que o
    `build_zip.py` usa no nome do arquivo;
  - tag do Git (`v1.0.0`) e ficha do catálogo (`version = "1.0.0"`).
- Licença livre declarada (GPL-3.0-or-later, a mesma do IngeTrazo) e cabeçalho
  `SPDX-License-Identifier` nos arquivos `.py` — exigência do catálogo.

## 2. Gerar o arquivo de distribuição

```bash
python build_zip.py
```

Gera `dist/igz_frame_overlay-v1.0.0.zip` — uma única pasta `igz_frame_overlay/`
com `__init__.py` dentro, sem `__pycache__`, sem `Desenvolvimento/` — e imprime
o tamanho, o número de arquivos e o `sha256`.

O arquivo é reprodutível (membros ordenados, data fixa): recompilar as mesmas
fontes produz o mesmo `sha256`. A `LICENSE` da raiz entra no pacote como
`igz_frame_overlay/LICENSE`, sem alterar a árvore de código.

`dist/` não é versionado (está no `.gitignore`): o ZIP é publicado como *asset*
da release.

## 3. Publicar no GitHub

```bash
git tag v1.0.0
git push origin main --tags
gh release create v1.0.0 dist/igz_frame_overlay-v1.0.0.zip \
  --title "Frame Overlay 1.0.0" \
  --notes "Primeira versão pública: overlay de enquadramento em tempo real, cenas salvas por modelo e exportação de recortes em PNG/JPG."
```

O endereço que o catálogo usa é o do *asset* da release:

```
https://github.com/em-rezende/Ingetrazo-igz-frame-overlay/releases/download/v1.0.0/igz_frame_overlay-v1.0.0.zip
```

Sempre com a **tag** no endereço, nunca com `main`: o catálogo exige que o
arquivo revisado não mude depois.

## 4. Ficha do catálogo

`catalog/igz_frame_overlay.toml` é a cópia pronta da ficha, com o `sha256`
impresso pelo `build_zip.py`. Em cada versão nova, atualize `version`,
`download` e `sha256` — e só isso.

## 5. Pull request no catálogo (somente com autorização)

No repositório `ingelibre/ingetrazo-extensions`:

1. **Add file ▸ Create new file** dentro de `extensions/`, com o nome
   `igz_frame_overlay.toml`, colando o conteúdo de
   `catalog/igz_frame_overlay.toml`.
2. **Add file ▸ Upload files** em `screenshots/` com a captura
   `igz_frame_overlay.png` (PNG/JPG/WEBP, menos de 600 KB — a deste repositório
   tem 1200×750 e ~220 KB).
3. **Propose changes** ▸ **Create pull request**.

Um robô verifica a ficha em cerca de um minuto: campos completos, licença
livre, `sha256` igual ao do arquivo baixado e a existência de `setup(app)` ou
de uma classe `Tool`. Ele **lê o código e nunca o executa**. Depois um
mantenedor do IngeTrazo aprova, e a página se atualiza sozinha.

A ficha entra como **Comunidade** até um mantenedor ler o arquivo exato; nesse
momento passa a **Revisada**. Uma versão nova volta para **Comunidade**.

## 6. Instalação pelo usuário

**Extensions ▸ Manage extensions…** dentro do IngeTrazo baixa o ZIP, confere o
`sha256` e instala em:

- Windows: `%APPDATA%\ingetrazo\plugins\igz_frame_overlay\`
- Linux/macOS: `~/.local/share/ingetrazo/plugins/igz_frame_overlay/`

Reiniciar o IngeTrazo carrega a barra de ferramentas, o painel e o menu
**Frame Overlay**.
