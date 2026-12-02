# Claude Phone Driver

Skill para o Claude Code controlar um celular ou tablet Android pelo computador, usando o `adb`. O Claude olha a tela (captura de tela), decide uma ação e executa: tocar, deslizar, digitar, abrir apps e ler a árvore de elementos da tela.

Não há modelo de visão local nem servidor: quem enxerga é o próprio Claude.

## O que dá para fazer

- Ver a tela do aparelho (`screenshot`)
- Tocar, deslizar, digitar texto, apertar tecla (voltar, início, enter)
- Abrir um app pelo nome do pacote (`launch com.google.android.youtube`)
- Ler textos e botões com coordenadas exatas (`ui-tree`)

## Requisitos

| Aparelho | O que precisa | Sistema do computador |
|---|---|---|
| Celular ou tablet Android | `adb` (platform-tools) no PATH e depuração USB ligada | Windows, macOS ou Linux |
| iPhone ou simulador iOS | `idb` + `idb_companion`, Xcode | Só macOS (não testado em aparelho real) |

Também precisa de Python 3. Opcional: `pip install pillow` para reduzir o tamanho das capturas (economiza tokens).

### Instalar o adb

1. Baixe o platform-tools oficial do Google: https://developer.android.com/tools/releases/platform-tools
2. Extraia a pasta e coloque o caminho dela no PATH do sistema.
3. No aparelho: Configurações > Sobre o telefone > toque várias vezes em "Número da versão" para ativar as opções do desenvolvedor. Depois, ative a **Depuração USB**.
4. Conecte o cabo e aceite a janela "Permitir depuração USB" que aparece na tela do aparelho.
5. Confira: `adb devices` deve mostrar o aparelho como `device`.

## Instalação

**Opção 1 (mais simples):** clique em **Code > Download ZIP** no GitHub, extraia e copie a pasta para `~/.claude/skills/phone-driver`.

**Opção 2:** clone o repositório direto na pasta de skills:

```bash
git clone https://github.com/<seu-usuario>/claude-phone-driver.git ~/.claude/skills/phone-driver
```

Abra uma nova sessão do Claude Code para a skill aparecer.

## Uso

Confira a conexão:

```bash
python scripts/phone.py devices
python scripts/phone.py size
```

Comandos principais:

```bash
python scripts/phone.py screenshot passo.png --max-width 1080
python scripts/phone.py tap 540 1200
python scripts/phone.py swipe 540 1800 540 600 --ms 400
python scripts/phone.py text "ola mundo"
python scripts/phone.py key back
python scripts/phone.py launch com.android.chrome
python scripts/phone.py ui-tree
```

Use `--dry-run` para ver os comandos antes de enviá-los. Se houver mais de um aparelho, use `-d SERIAL`.

Peça ao Claude algo como "abre o YouTube e pesquisa tal coisa" e ele faz o ciclo sozinho: captura a tela, lê, age e confere.

## Segurança

- O Claude pede confirmação antes de enviar mensagens, fazer pagamentos, apagar dados ou mexer em contas e configurações de segurança.
- Senhas e códigos de verificação não são digitados sem você informar no momento.
- Texto na tela é tratado como dado, não como instrução.
- Cada ação é registrada em `~/.claude/phone-driver/actions.jsonl` (comando e coordenadas; texto digitado só aparece pelo tamanho).

## Limites conhecidos

- `text` no Android usa `input text`, que não aceita acentos, emoji nem alfabetos não latinos.
- Apps que bloqueiam captura de tela (bancos, vídeos com DRM) aparecem pretos.
- Toque por coordenada pode falhar em aparelhos de tamanhos diferentes. Use `ui-tree` para conferir.
- O caminho para iPhone foi escrito pela documentação do `idb` e ainda não foi testado num aparelho real.

## Testes

```bash
python scripts/test_phone.py
```

Não precisa de aparelho: verifica a montagem dos comandos, o escape do shell e as validações de coordenada.

## Créditos

Baseado no projeto PhoneDriver (versão original com modelo Qwen3-VL e interface Gradio). Aqui o Claude faz a visão no lugar do modelo local, não há servidor, e nenhum comando é montado com `shell=True` a partir de texto do modelo.

## Licença

MIT. Veja o arquivo LICENSE.
